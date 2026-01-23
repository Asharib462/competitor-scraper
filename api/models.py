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
    key: str
    value: str


class CompatibleCoil(BaseModel):
    """Compatible coil information"""
    model_number: str
    voltage: str
    frequency: str
    power: str


class Product(BaseModel):
    """Product information"""
    id: int
    product_code: Optional[str] = None  # Actual order code (e.g., '042N2208')
    model_number: str
    type_designation: Optional[str] = None  # Type designation (e.g., 'DCL 303', '48-DM')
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

    # Filter drier specific fields
    outlet_size_mm: Optional[float] = None
    connection_size: Optional[str] = None  # DN size (e.g., 'DN 40')
    connection_solder_size_in: Optional[float] = None
    connection_weld_size_in: Optional[float] = None
    filter_application: Optional[str] = None

    # TXV / Expansion valve specific fields
    capacity_kw: Optional[float] = None  # Orifice capacity in kW
    capacity_tr: Optional[float] = None  # Orifice capacity in Tons of Refrigeration
    bleed_percent: Optional[float] = None  # Bleed percentage
    equalization_size_in: Optional[float] = None  # External equalization size (inches)
    equalization_connection_type: Optional[str] = None  # Equalization connection type
    equalizer_tube_length_in: Optional[float] = None  # Equalizer capillary tube length (inches)
    direction: Optional[str] = None  # Straightway, Angleway, etc.
    check_valve: Optional[str] = None  # Yes/No for built-in check valve
    capillary_tube_length_in: Optional[float] = None  # Capillary tube length (inches)
    mop_point_c: Optional[float] = None  # MOP (Maximum Operating Pressure) point in Celsius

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
    # Matched product
    danfoss_product: dict
    # Match info
    match_score: float = Field(..., ge=0, le=100, description="Match percentage")
    match_type: str = Field(..., description="exact, equivalent, similar, or alternative")
    key_specs: List[KeySpec] = []
    differences: List[str] = []


class MatchRequest(BaseModel):
    """Request body for /match endpoint"""
    category: ProductCategory
    label_text: str = Field(..., min_length=1, description="Text from product label")


class ScanMatchResponse(BaseModel):
    """Response from /match and /scan endpoint - text-based product matching"""
    parsed_info: Optional[Any] # todo: define a proper model for this
    competitor_product: Optional[dict] # todo: define a proper model for this
    matches: List[ProductMatch]


class CategoryKeySpec(BaseModel):
    """Key specification definition for a category"""
    key: str = Field(..., description="Display name for the spec")
    id: str = Field(..., description="Database column identifier")
    order: int = Field(..., description="Display order (0 = highest priority)")


class Category(BaseModel):
    """Product category with its key specifications"""
    value: str = Field(..., description="Category identifier")
    key_specs: List[CategoryKeySpec] = Field(..., description="Key specs for matching")


class CategoriesResponse(BaseModel):
    """Response containing all product categories and their key specs"""
    categories: List[Category]
