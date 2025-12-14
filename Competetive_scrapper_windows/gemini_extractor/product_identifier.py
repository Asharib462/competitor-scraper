"""
Gemini Vision-Based Product Identifier
Uses Google's Gemini 2.5 Pro API to extract product identification information from images.

This module provides production-ready extraction of:
- Model numbers, serial numbers, product names
- Brand, series, catalog numbers
- Technical specifications visible on product labels/nameplates

Integration with existing competitor-scraper pipeline for image-based product identification.
"""

import json
import logging
import time
from pathlib import Path
from typing import Dict, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum

try:
    import google.generativeai as genai
except ImportError as e:
    raise ImportError(
        "Missing dependency: google-generativeai. "
        "Install with: pip install google-generativeai"
    ) from e


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """Base exception for extraction errors."""
    pass


class ValidationError(ExtractionError):
    """Raised when response validation fails."""
    pass


class APIError(ExtractionError):
    """Raised when API calls fail."""
    pass


@dataclass
class ProductIdentification:
    """Structured product identification data."""
    model_number: Optional[str] = None
    product_name: Optional[str] = None
    series: Optional[str] = None
    brand: Optional[str] = None
    catalog_number: Optional[str] = None
    serial_number: Optional[str] = None
    confidence: float = 0.0
    source_text: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)

    def is_valid(self) -> bool:
        """Check if identification has meaningful data."""
        return any([
            self.model_number,
            self.product_name,
            self.brand,
            self.catalog_number
        ])


class GeminiProductIdentifier:
    """
    Production-ready Gemini Vision API client for product identification.

    Features:
    - Automatic retry with exponential backoff
    - Response validation
    - Confidence scoring
    - Comprehensive logging
    - Cost tracking (API call counts)
    """

    # Vision extraction prompt
    EXTRACTION_PROMPT = """You are an expert at reading industrial and technical product labels.
Inspect the attached image carefully.

TASK:
Extract every piece of text that uniquely identifies the product — such as:
- model number
- product name
- series or family
- brand or manufacturer
- catalog number / ordering code
- serial number (if visible)
- any other relevant identifiers (e.g., voltage, capacity) that may help confirm the model.

Return a single JSON object strictly in this schema:

{
  "model_number": "string or null",
  "product_name": "string or null",
  "series": "string or null",
  "brand": "string or null",
  "catalog_number": "string or null",
  "serial_number": "string or null",
  "confidence": 0.0,
  "source_text": "exact text snippet from image"
}

Rules:
- Confidence ∈ [0,1]. Base it on text clarity and completeness.
- If something isn't visible, set it to null.
- source_text should contain the exact text you read from the label
- Output valid JSON only. No markdown or commentary.
"""

    def __init__(
        self,
        api_key: str,
        model_name: str = "gemini-2.5-pro",  # Pin to specific version
        max_retries: int = 3,
        retry_delays: list = None
    ):
        """
        Initialize the product identifier.

        Args:
            api_key: Gemini API key
            model_name: Gemini model to use (default: gemini-2.5-pro)
            max_retries: Maximum retry attempts for API calls
            retry_delays: List of delays (seconds) between retries
        """
        if not api_key:
            raise ValueError("API key is required")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(model_name)
        self.model_name = model_name
        self.max_retries = max_retries
        self.retry_delays = retry_delays or [1, 2, 4]  # Exponential backoff

        # Metrics
        self.api_calls = 0
        self.successful_calls = 0
        self.failed_calls = 0

        logger.info(f"Initialized GeminiProductIdentifier with model: {model_name}")

    def identify_from_file(
        self,
        image_path: str,
        validate: bool = True
    ) -> ProductIdentification:
        """
        Extract product identification from an image file.

        Args:
            image_path: Path to image file (jpg, png, etc.)
            validate: Whether to validate the response

        Returns:
            ProductIdentification object

        Raises:
            FileNotFoundError: If image doesn't exist
            ValidationError: If validation fails
            APIError: If API calls fail after retries
        """
        image_path = Path(image_path)

        if not image_path.exists():
            raise FileNotFoundError(f"Image not found: {image_path}")

        logger.info(f"Processing image: {image_path}")

        # Upload image
        try:
            from PIL import Image
            img = Image.open(image_path)
            logger.debug(f"Image loaded: {img.size[0]}x{img.size[1]} pixels")
        except Exception as e:
            raise APIError(f"Failed to load image: {e}") from e

        # Extract with retry logic
        response_data = self._extract_with_retry(img)

        # Parse and validate
        product_id = self._parse_response(response_data, validate=validate)

        logger.info(
            f"Extraction complete: model={product_id.model_number}, "
            f"brand={product_id.brand}, confidence={product_id.confidence:.2f}"
        )

        return product_id

    def _extract_with_retry(self, image) -> Dict[str, Any]:
        """
        Call Gemini API with retry logic.

        Args:
            image: PIL Image object

        Returns:
            Parsed JSON response

        Raises:
            APIError: If all retries fail
        """
        last_error = None

        for attempt in range(self.max_retries):
            self.api_calls += 1

            try:
                logger.debug(f"API call attempt {attempt + 1}/{self.max_retries}")

                # Make API call
                response = self.model.generate_content(
                    [self.EXTRACTION_PROMPT, image],
                    generation_config={
                        "temperature": 0.1,  # Low temperature for consistent extraction
                        "top_p": 0.95,
                        "top_k": 40
                    }
                )

                # Extract text
                response_text = self._extract_response_text(response)

                if not response_text:
                    raise APIError("Empty response from API")

                # Parse JSON
                data = self._parse_json(response_text)

                self.successful_calls += 1
                logger.debug(f"API call successful on attempt {attempt + 1}")
                return data

            except (json.JSONDecodeError, APIError) as e:
                last_error = e
                logger.warning(f"Attempt {attempt + 1} failed: {e}")

                if attempt < self.max_retries - 1:
                    delay = self.retry_delays[min(attempt, len(self.retry_delays) - 1)]
                    logger.info(f"Retrying in {delay} seconds...")
                    time.sleep(delay)
                else:
                    self.failed_calls += 1

            except Exception as e:
                # Non-retryable errors
                self.failed_calls += 1
                logger.error(f"Non-retryable error: {e}")
                raise APIError(f"API call failed: {e}") from e

        # All retries exhausted
        raise APIError(
            f"Failed after {self.max_retries} attempts. Last error: {last_error}"
        )

    def _extract_response_text(self, response) -> str:
        """Extract text from Gemini API response."""
        try:
            # Try direct text attribute
            if hasattr(response, 'text') and response.text:
                return response.text

            # Try candidates
            if hasattr(response, 'candidates') and response.candidates:
                cand = response.candidates[0]
                if hasattr(cand, 'content') and hasattr(cand.content, 'parts'):
                    parts = cand.content.parts
                    return "".join(getattr(p, "text", "") for p in parts)

            return ""

        except Exception as e:
            logger.error(f"Failed to extract response text: {e}")
            return ""

    def _parse_json(self, text: str) -> Dict[str, Any]:
        """
        Parse JSON from response text with fallback strategies.

        Args:
            text: Response text that should contain JSON

        Returns:
            Parsed JSON dict

        Raises:
            json.JSONDecodeError: If parsing fails
        """
        text = text.strip()

        # Strategy 1: Direct parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Strategy 2: Remove markdown code fences
        import re
        text = re.sub(r'^```(?:json)?\s*|\s*```$', '', text, flags=re.MULTILINE)
        text = text.strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # Strategy 3: Find JSON object in text
        match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except json.JSONDecodeError:
                pass

        # All strategies failed
        raise json.JSONDecodeError(
            f"Could not parse JSON from response: {text[:200]}...",
            text,
            0
        )

    def _parse_response(
        self,
        data: Dict[str, Any],
        validate: bool = True
    ) -> ProductIdentification:
        """
        Parse API response into ProductIdentification.

        Args:
            data: Parsed JSON response
            validate: Whether to validate the response

        Returns:
            ProductIdentification object

        Raises:
            ValidationError: If validation fails
        """
        try:
            product_id = ProductIdentification(
                model_number=data.get("model_number"),
                product_name=data.get("product_name"),
                series=data.get("series"),
                brand=data.get("brand"),
                catalog_number=data.get("catalog_number"),
                serial_number=data.get("serial_number"),
                confidence=float(data.get("confidence", 0.0)),
                source_text=data.get("source_text")
            )

            if validate:
                self._validate_product_id(product_id)

            return product_id

        except (KeyError, TypeError, ValueError) as e:
            raise ValidationError(f"Invalid response format: {e}") from e

    def _validate_product_id(self, product_id: ProductIdentification):
        """
        Validate ProductIdentification data.

        Raises:
            ValidationError: If validation fails
        """
        # Check confidence range
        if not 0.0 <= product_id.confidence <= 1.0:
            raise ValidationError(
                f"Confidence must be in [0,1], got {product_id.confidence}"
            )

        # Check if any meaningful data extracted
        if not product_id.is_valid():
            logger.warning(
                "No meaningful product identification data extracted. "
                "Image may not contain product labels."
            )

    def get_metrics(self) -> Dict[str, int]:
        """Get API usage metrics."""
        return {
            "total_calls": self.api_calls,
            "successful_calls": self.successful_calls,
            "failed_calls": self.failed_calls,
            "success_rate": (
                self.successful_calls / self.api_calls * 100
                if self.api_calls > 0 else 0.0
            )
        }

    def export_to_json(
        self,
        product_id: ProductIdentification,
        output_path: str
    ):
        """
        Export product identification to JSON file.

        Args:
            product_id: ProductIdentification object
            output_path: Path to output JSON file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(product_id.to_dict(), f, indent=2, ensure_ascii=False)

        logger.info(f"Exported to: {output_path}")


def main():
    """CLI interface for product identification."""
    import argparse
    import os

    parser = argparse.ArgumentParser(
        description="Extract product identification from images using Gemini Vision"
    )
    parser.add_argument(
        "--api-key",
        default=os.getenv("GEMINI_API_KEY"),
        help="Gemini API key (or set GEMINI_API_KEY env var)"
    )
    parser.add_argument(
        "--image",
        required=True,
        help="Path to image file"
    )
    parser.add_argument(
        "--model",
        default="gemini-2.5-pro",
        help="Gemini model name (default: gemini-2.5-pro)"
    )
    parser.add_argument(
        "--out",
        help="Output JSON file path (optional)"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    # Configure logging
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Check API key
    if not args.api_key:
        logger.error("API key required. Use --api-key or set GEMINI_API_KEY env var.")
        return 1

    try:
        # Initialize identifier
        identifier = GeminiProductIdentifier(
            api_key=args.api_key,
            model_name=args.model
        )

        # Extract product info
        product_id = identifier.identify_from_file(args.image)

        # Output results
        if args.out:
            identifier.export_to_json(product_id, args.out)
            print(f"✅ Saved to: {args.out}")
        else:
            print(json.dumps(product_id.to_dict(), indent=2, ensure_ascii=False))

        # Show metrics
        metrics = identifier.get_metrics()
        logger.info(f"API calls: {metrics['total_calls']}, Success rate: {metrics['success_rate']:.1f}%")

        return 0

    except Exception as e:
        logger.error(f"Failed: {e}")
        return 1


if __name__ == "__main__":
    import sys
    sys.exit(main())
