"""
Pydantic models for API request/response validation
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class ProductCategory(str, Enum):
    """Available product categories for matching"""
    SOLENOID_VALVE = "solenoid_valve"
    SOLENOID_COIL = "solenoid_coil"
    EXPANSION_VALVE = "expansion_valve"
    FILTER_DRIER = "filter_drier"
    CHECK_VALVE = "check_valve"
    BALL_VALVE = "ball_valve"


class KeySpec(BaseModel):
    """Key specification with match status"""
    name: str
    value: str
    status: str = Field(..., description="match, different, or neutral")
    icon: str


class CompatibleCoil(BaseModel):
    """Compatible coil information"""
    model_number: str
    voltage: str
    frequency: str
    power: str


class Product(BaseModel):
    """Product information"""
    id: int
    model_number: str
    product_name: Optional[str] = None
    series: Optional[str] = None
    manufacturer: str
    product_type: Optional[str] = None

    # Physical specs - Connection
    inlet_connection_type: Optional[str] = None
    inlet_size_in: Optional[float] = None
    outlet_connection_type: Optional[str] = None
    outlet_size_in: Optional[float] = None
    connection_type: Optional[str] = None
    connection_size_in: Optional[float] = None
    port_size_in: Optional[float] = None

    # Pressure
    max_working_pressure_psi: Optional[float] = None
    max_diff_pressure_psi: Optional[float] = None
    min_diff_pressure_psi: Optional[float] = None

    # Temperature
    medium_temp_min_c: Optional[float] = None
    medium_temp_max_c: Optional[float] = None
    ambient_temp_min_c: Optional[float] = None
    ambient_temp_max_c: Optional[float] = None

    # Electrical
    voltage_ac: Optional[float] = None
    voltage_dc: Optional[float] = None
    voltage_range: Optional[str] = None
    frequency_hz: Optional[float] = None
    frequency_range: Optional[str] = None
    power_watts: Optional[float] = None

    # Flow
    cv_value: Optional[float] = None
    kv_value: Optional[float] = None
    orifice_size_mm: Optional[float] = None

    # Materials
    body_material: Optional[str] = None
    seal_material: Optional[str] = None

    # Operation
    valve_operation: Optional[str] = None

    # Additional information
    enclosure: Optional[str] = None
    coil_compatibility: Optional[str] = None
    notes: Optional[str] = None

    # Refrigerants
    refrigerants: List[str] = []


class FieldMatch(BaseModel):
    """Individual field match information"""
    field_name: str = Field(..., description="Field name (e.g., 'Orifice Size', 'Voltage')")
    competitor_value: str = Field(..., description="Competitor product value")
    danfoss_value: str = Field(..., description="Danfoss product value")
    match_score: float = Field(..., ge=0, le=100, description="Match percentage for this field")
    icon: str = Field(..., description="Icon for this field")


class DanfossEquivalent(BaseModel):
    """Danfoss equivalent product with match information"""
    match_score: float = Field(..., ge=0, le=100, description="Match percentage")
    match_type: str = Field(..., description="exact, equivalent, similar, or alternative")
    product: Product
    key_specs: List[KeySpec]
    compatible_coils: List[CompatibleCoil] = []
    differences: List[str] = []
    field_matches: List[FieldMatch] = Field(default=[], description="Individual field match details")


class SearchResponse(BaseModel):
    """Search response with Danfoss equivalents"""
    query: Dict[str, str] = Field(..., description="Original search query")
    total_results: int
    danfoss_equivalents: List[DanfossEquivalent]


class AutocompleteSuggestion(BaseModel):
    """Autocomplete suggestion"""
    model_number: str
    manufacturer: str
    product_name: Optional[str] = None


class AutocompleteResponse(BaseModel):
    """Autocomplete response"""
    suggestions: List[Dict[str, Any]]


class ProductDetailResponse(BaseModel):
    """Detailed product information response"""
    product: Product
    compatible_coils: List[CompatibleCoil] = []


class ErrorResponse(BaseModel):
    """Error response"""
    detail: str
    error_code: Optional[str] = None


class ImageIdentificationResponse(BaseModel):
    """Response from image-based product identification"""
    model_number: Optional[str] = None
    product_name: Optional[str] = None
    series: Optional[str] = None
    brand: Optional[str] = None
    catalog_number: Optional[str] = None
    serial_number: Optional[str] = None
    confidence: float = Field(..., ge=0, le=1, description="Confidence score 0-1")
    source_text: Optional[str] = None


class ProductMatch(BaseModel):
    """A single product match result with full product details"""
    # Identification
    product_code: Optional[str] = None  # Actual order code (e.g., '042N2208')
    model_number: str                    # Product type (e.g., 'EVR 18')
    product_name: Optional[str] = None
    series: Optional[str] = None
    manufacturer: str
    product_type: Optional[str] = None

    # Match info
    match_score: float = Field(..., ge=0, le=100, description="Match percentage")
    match_type: str = Field(..., description="exact, equivalent, similar, or alternative")
    key_specs: List[KeySpec] = []
    differences: List[str] = []

    # Connection specs
    inlet_connection_type: Optional[str] = None
    inlet_size_in: Optional[float] = None
    outlet_connection_type: Optional[str] = None
    outlet_size_in: Optional[float] = None
    orifice_size_mm: Optional[float] = None

    # Pressure & Temperature
    max_working_pressure_psi: Optional[float] = None
    medium_temp_min_c: Optional[float] = None
    medium_temp_max_c: Optional[float] = None

    # Electrical
    voltage_ac: Optional[float] = None
    voltage_dc: Optional[float] = None
    frequency_hz: Optional[float] = None
    power_watts: Optional[float] = None

    # Flow
    cv_value: Optional[float] = None
    kv_value: Optional[float] = None

    # Additional
    refrigerants: List[str] = []
    valve_operation: Optional[str] = None
    notes: Optional[str] = None


class ScanResponse(BaseModel):
    """Response from /scan endpoint - image-based product matching"""
    success: bool
    category: str
    extracted_info: ImageIdentificationResponse
    matches: List[ProductMatch]
    total_matches: int
    message: Optional[str] = None


class MatchRequest(BaseModel):
    """Request body for /match endpoint"""
    category: ProductCategory
    label_text: str = Field(..., min_length=1, description="Text from product label")


class MatchResponse(BaseModel):
    """Response from /match endpoint - text-based product matching"""
    success: bool
    category: str
    input_text: str
    parsed_info: Dict[str, Any] = Field(default={}, description="Parsed product info from text")
    matches: List[ProductMatch]
    total_matches: int
    message: Optional[str] = None
