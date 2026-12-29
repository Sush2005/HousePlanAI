
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


SCHEMA_VERSION = "1.0"


Direction = Literal[
    "N",
    "NE",
    "E",
    "SE",
    "S",
    "SW",
    "W",
    "NW",
    "C",
]


PlotFacing = Literal[
    "north",
    "east",
    "south",
    "west",
]


VastuMode = Literal[
    "flexible",
    "balanced",
    "strict",
]


RoomType = Literal[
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


SUPPORTED_DIRECTIONS = [
    "N", "NE", "E", "SE",
    "S", "SW", "W", "NW", "C",
]


SUPPORTED_ROOM_TYPES = [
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


# ---------------------------------------------------------
# Base schema
# ---------------------------------------------------------

class VastuBaseModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )


# ---------------------------------------------------------
# User preferences
# ---------------------------------------------------------

class VastuPreferences(VastuBaseModel):

    enabled: bool = False

    plot_facing: PlotFacing | None = None

    mode: VastuMode = "balanced"

    @field_validator(
        "plot_facing",
        "mode",
        mode="before",
    )
    @classmethod
    def normalize_values(cls, value):

        if isinstance(value, str):
            return value.strip().lower()

        return value

    @model_validator(mode="after")
    def validate_orientation(self):

        if self.enabled and self.plot_facing is None:

            raise ValueError(
                "Plot facing is required when "
                "Vastu planning is enabled."
            )

        return self


# ---------------------------------------------------------
# Individual Vastu rule
# ---------------------------------------------------------

class VastuRule(VastuBaseModel):

    id: str = Field(
        min_length=1,
        max_length=100,
    )

    room_type: RoomType

    preferred_directions: list[Direction] = Field(
        min_length=1,
    )

    alternative_directions: list[Direction] = Field(
        default_factory=list,
    )

    discouraged_directions: list[Direction] = Field(
        default_factory=list,
    )

    weight: int = Field(
        ge=1,
        le=10,
        strict=True,
    )

    description: str = Field(
        min_length=1,
    )

    suggestion: str = Field(
        min_length=1,
    )

    sources: list[str] = Field(
        default_factory=list,
    )

    @field_validator(
        "preferred_directions",
        "alternative_directions",
        "discouraged_directions",
        mode="before",
    )
    @classmethod
    def normalize_directions(cls, values):

        if not isinstance(values, list):
            return values

        return [
            value.strip().upper()
            if isinstance(value, str)
            else value
            for value in values
        ]

    @model_validator(mode="after")
    def validate_direction_groups(self):

        groups = [
            self.preferred_directions,
            self.alternative_directions,
            self.discouraged_directions,
        ]

        for group in groups:

            if len(group) != len(set(group)):

                raise ValueError(
                    "Duplicate directions are not allowed."
                )

        preferred = set(
            self.preferred_directions
        )

        alternative = set(
            self.alternative_directions
        )

        discouraged = set(
            self.discouraged_directions
        )

        if (
            preferred & alternative
            or preferred & discouraged
            or alternative & discouraged
        ):

            raise ValueError(
                "Direction groups must not overlap."
            )

        return self


# ---------------------------------------------------------
# Complete knowledge base
# ---------------------------------------------------------

class VastuKnowledgeBase(VastuBaseModel):

    version: Literal["1.0"]

    name: str = Field(
        min_length=1,
    )

    description: str = Field(
        min_length=1,
    )

    reference_frame: Literal[
        "building_footprint"
    ]

    traditional_guidelines: Literal[True]

    scientifically_validated: Literal[False]

    sources_verified: bool = False

    rules: list[VastuRule] = Field(
        min_length=1,
    )

    @model_validator(mode="after")
    def validate_unique_rules(self):

        rule_ids = [
            rule.id
            for rule in self.rules
        ]

        room_types = [
            rule.room_type
            for rule in self.rules
        ]

        if len(rule_ids) != len(set(rule_ids)):

            raise ValueError(
                "Duplicate Vastu rule IDs found."
            )

        if len(room_types) != len(set(room_types)):

            raise ValueError(
                "Multiple placement rules for the "
                "same room type are not supported "
                "in version 1.0."
            )

        return self


# ---------------------------------------------------------
# Public validation functions
# ---------------------------------------------------------

def validate_vastu_preferences(data):

    return VastuPreferences.model_validate(
        data
    ).model_dump()


def validate_vastu_rule(data):

    return VastuRule.model_validate(
        data
    ).model_dump()


def validate_vastu_knowledge_base(data):

    return VastuKnowledgeBase.model_validate(
        data
    ).model_dump()
