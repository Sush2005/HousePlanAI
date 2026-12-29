
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    field_validator,
    model_validator,
)


# ============================================================
# 1. SUPPORTED VALUES
# ============================================================

SCHEMA_VERSION = "1.0"

MATERIAL_CATEGORIES = [
    "wall",
    "flooring",
    "roofing",
    "door",
    "window",
    "wall_finish",
    "waterproofing",
    "countertop",
    "outdoor_surface",
]

SUPPORTED_ROOM_TYPES = [
    "Building",
    "LivingRoom",
    "MasterRoom",
    "CommonRoom",
    "Kitchen",
    "Bathroom",
    "DiningRoom",
    "PoojaRoom",
    "Storage",
    "Garden",
    "Parking",
]

BUDGET_LEVELS = [
    "economy",
    "standard",
    "premium",
]

CLIMATE_TYPES = [
    "hot_humid",
    "hot_dry",
    "moderate",
    "cold",
    "heavy_rainfall",
    "unknown",
]

ARCHITECTURAL_STYLES = [
    "modern",
    "traditional",
    "minimalist",
    "contemporary",
]

MAINTENANCE_LEVELS = [
    "low",
    "medium",
    "high",
]


# ============================================================
# 2. USER PREFERENCE SCHEMA
# ============================================================

class MaterialPreferences(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True,
    )

    location: str = Field(
        min_length=2,
        max_length=100,
    )

    budget: Literal[
        "economy",
        "standard",
        "premium",
    ] = "standard"

    climate: Literal[
        "hot_humid",
        "hot_dry",
        "moderate",
        "cold",
        "heavy_rainfall",
        "unknown",
    ] = "unknown"

    style: Literal[
        "modern",
        "traditional",
        "minimalist",
        "contemporary",
    ] = "modern"

    maintenance: Literal[
        "low",
        "medium",
        "high",
    ] = "low"

    eco_friendly: bool = False

    @field_validator(
        "budget",
        "climate",
        "style",
        "maintenance",
        mode="before",
    )
    @classmethod
    def normalize_preference(cls, value):

        if isinstance(value, str):

            return (
                value.strip()
                .lower()
                .replace(" ", "_")
                .replace("-", "_")
            )

        return value


# ============================================================
# 3. INDIVIDUAL MATERIAL SCHEMA
# ============================================================

class MaterialRecord(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=True,
    )

    id: str = Field(min_length=1)

    name: str = Field(min_length=1)

    category: Literal[
        "wall",
        "flooring",
        "roofing",
        "door",
        "window",
        "wall_finish",
        "waterproofing",
        "countertop",
        "outdoor_surface",
    ]

    description: str = Field(min_length=10)

    suitable_rooms: list[str] = Field(
        min_length=1
    )

    budget_levels: list[str] = Field(
        min_length=1
    )

    suitable_climates: list[str] = Field(
        min_length=1
    )

    styles: list[str] = Field(
        min_length=1
    )

    durability: int = Field(
        ge=1,
        le=5,
    )

    maintenance: Literal[
        "low",
        "medium",
        "high",
    ]

    eco_friendly: bool

    advantages: list[str] = Field(
        min_length=1
    )

    limitations: list[str] = Field(
        min_length=1
    )

    # Optional source references for future expansion.
    sources: list[str] = Field(
        default_factory=list
    )

    # --------------------------------------------------------
    # Validate room types
    # --------------------------------------------------------

    @field_validator("suitable_rooms")
    @classmethod
    def validate_room_types(cls, values):

        invalid = set(values) - set(
            SUPPORTED_ROOM_TYPES
        )

        if invalid:

            raise ValueError(
                f"Unsupported room types: "
                f"{sorted(invalid)}"
            )

        return list(dict.fromkeys(values))

    # --------------------------------------------------------
    # Validate budget levels
    # --------------------------------------------------------

    @field_validator("budget_levels")
    @classmethod
    def validate_budget_levels(cls, values):

        invalid = set(values) - set(
            BUDGET_LEVELS
        )

        if invalid:

            raise ValueError(
                f"Invalid budget levels: "
                f"{sorted(invalid)}"
            )

        return list(dict.fromkeys(values))

    # --------------------------------------------------------
    # Validate climate compatibility
    # --------------------------------------------------------

    @field_validator("suitable_climates")
    @classmethod
    def validate_climates(cls, values):

        allowed = (
            set(CLIMATE_TYPES)
            - {"unknown"}
        ) | {"all"}

        invalid = set(values) - allowed

        if invalid:

            raise ValueError(
                f"Invalid climates: "
                f"{sorted(invalid)}"
            )

        if "all" in values:
            return ["all"]

        return list(dict.fromkeys(values))

    # --------------------------------------------------------
    # Validate architectural styles
    # --------------------------------------------------------

    @field_validator("styles")
    @classmethod
    def validate_styles(cls, values):

        allowed = set(
            ARCHITECTURAL_STYLES
        ) | {"all"}

        invalid = set(values) - allowed

        if invalid:

            raise ValueError(
                f"Invalid styles: "
                f"{sorted(invalid)}"
            )

        if "all" in values:
            return ["all"]

        return list(dict.fromkeys(values))

    # --------------------------------------------------------
    # Validate textual properties
    # --------------------------------------------------------

    @field_validator(
        "advantages",
        "limitations",
        "sources",
    )
    @classmethod
    def validate_text_entries(cls, values):

        cleaned = []

        for value in values:

            value = value.strip()

            if not value:

                raise ValueError(
                    "Empty text entries are not allowed."
                )

            cleaned.append(value)

        return list(dict.fromkeys(cleaned))


# ============================================================
# 4. COMPLETE KNOWLEDGE BASE SCHEMA
# ============================================================

class MaterialKnowledgeBase(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    version: Literal["1.0"]

    materials: list[MaterialRecord] = Field(
        min_length=1
    )

    @model_validator(mode="after")
    def validate_unique_material_ids(self):

        material_ids = [
            material.id
            for material in self.materials
        ]

        if len(material_ids) != len(
            set(material_ids)
        ):

            raise ValueError(
                "Duplicate material IDs detected."
            )

        return self


# ============================================================
# 5. PUBLIC VALIDATION FUNCTIONS
# ============================================================

def validate_material_preferences(data):

    preferences = (
        MaterialPreferences.model_validate(data)
    )

    return preferences.model_dump()


def validate_material_record(data):

    material = (
        MaterialRecord.model_validate(data)
    )

    return material.model_dump()


def validate_material_knowledge_base(data):

    knowledge_base = (
        MaterialKnowledgeBase.model_validate(data)
    )

    return knowledge_base.model_dump()
