
# ============================================================
# 1. IMPORTS
# ============================================================

from typing import Literal, Optional

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)

from utils.architectural_spec_v2 import (
    SUPPORTED_ROOM_TYPES,
    SUPPORTED_RELATIONSHIP_TYPES,
    SUPPORTED_LAYOUT_LOCATIONS,
    SUPPORTED_GEOGRAPHIC_LOCATIONS,
    SUPPORTED_SEQUENCE_DIRECTIONS,
)


# ============================================================
# 2. SUPPORTED VALUE TYPES
# ============================================================

RoomType = Literal[
    tuple(SUPPORTED_ROOM_TYPES)
]

RelationshipType = Literal[
    tuple(sorted(SUPPORTED_RELATIONSHIP_TYPES))
]

LocationType = Literal[
    tuple(sorted(
        SUPPORTED_LAYOUT_LOCATIONS
        | SUPPORTED_GEOGRAPHIC_LOCATIONS
    ))
]

SequenceDirection = Literal[
    tuple(sorted(SUPPORTED_SEQUENCE_DIRECTIONS))
]

MeasurementUnit = Literal["ft", "m"]

AreaUnit = Literal["sqft", "sqm"]

FacingDirection = Literal[
    "north",
    "south",
    "east",
    "west",
]

RoomSize = Literal[
    "small",
    "medium",
    "large",
]

DimensionMode = Literal[
    "exact",
    "minimum",
    "maximum",
    "preferred",
]

ConstraintPriority = Literal[
    "hard",
    "soft",
]

ParserStatus = Literal[
    "success",
    "clarification_required",
    "unsupported",
    "error",
]


# ============================================================
# 3. COMMON BASE SCHEMA
# ============================================================

class StrictSchema(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
    )


# ============================================================
# 4. PLOT SCHEMA
# ============================================================

class PlotSchema(StrictSchema):

    width: float = Field(gt=0)

    length: float = Field(gt=0)

    unit: MeasurementUnit

    facing: Optional[FacingDirection] = None


# ============================================================
# 5. BUILDING SCHEMA
# ============================================================

class BuildingSchema(StrictSchema):

    total_floors: Literal[1] = 1

    floor_level: Literal[0] = 0


# ============================================================
# 6. ROOM DIMENSION SCHEMA
# ============================================================

class RoomDimensionSchema(StrictSchema):

    width: Optional[float] = Field(
        default=None,
        gt=0,
    )

    length: Optional[float] = Field(
        default=None,
        gt=0,
    )

    unit: Optional[MeasurementUnit] = None

    mode: DimensionMode = "exact"

    priority: Optional[ConstraintPriority] = None

    weight: Optional[int] = Field(
        default=None,
        ge=1,
        le=10,
    )

    @model_validator(mode="after")
    def validate_dimensions(self):

        if self.width is None and self.length is None:

            raise ValueError(
                "At least one room dimension "
                "must be specified."
            )

        if (
            self.priority == "hard"
            and self.weight is not None
        ):

            raise ValueError(
                "Hard constraints cannot have weights."
            )

        if (
            self.mode == "preferred"
            and self.priority == "hard"
        ):

            raise ValueError(
                "Preferred dimensions cannot "
                "have hard priority."
            )

        return self


# ============================================================
# 7. ROOM AREA SCHEMA
# ============================================================

class RoomAreaSchema(StrictSchema):

    value: float = Field(gt=0)

    unit: AreaUnit

    mode: DimensionMode = "exact"

    priority: Optional[ConstraintPriority] = None

    weight: Optional[int] = Field(
        default=None,
        ge=1,
        le=10,
    )

    @model_validator(mode="after")
    def validate_area(self):

        if (
            self.priority == "hard"
            and self.weight is not None
        ):

            raise ValueError(
                "Hard constraints cannot have weights."
            )

        if (
            self.mode == "preferred"
            and self.priority == "hard"
        ):

            raise ValueError(
                "Preferred area cannot "
                "have hard priority."
            )

        return self


# ============================================================
# 8. ROOM SCHEMA
# ============================================================

class RoomSchema(StrictSchema):

    id: str = Field(min_length=1)

    type: RoomType

    size: Optional[RoomSize] = None

    dimensions: Optional[RoomDimensionSchema] = None

    area: Optional[RoomAreaSchema] = None

    attached_to: Optional[str] = None


# ============================================================
# 9. RELATIONSHIP SCHEMA
# ============================================================

class RelationshipSchema(StrictSchema):

    type: RelationshipType

    source: Optional[str] = None

    target: Optional[str] = None

    targets: Optional[list[str]] = None

    rooms: Optional[list[str]] = None

    location: Optional[LocationType] = None

    direction: Optional[SequenceDirection] = None

    axis: Optional[
        Literal["horizontal", "vertical", "either"]
    ] = None

    distance: Optional[float] = Field(
        default=None,
        gt=0,
    )

    unit: Optional[MeasurementUnit] = None

    priority: Optional[ConstraintPriority] = None

    weight: Optional[int] = Field(
        default=None,
        ge=1,
        le=10,
    )

    @model_validator(mode="after")
    def validate_relationship_structure(self):

        binary_types = {
            "left_of",
            "right_of",
            "behind",
            "in_front_of",
            "near",
            "far_from",
            "adjacent_to",
            "connected",
            "access",
        }

        allowed_fields = {
            "type",
            "priority",
            "weight",
        }

        # Binary relationships

        if self.type in binary_types:

            if not self.source or not self.target:

                raise ValueError(
                    f"{self.type} requires "
                    "source and target."
                )

            allowed_fields.update({
                "source",
                "target",
            })

            if self.type in {"near", "far_from"}:

                allowed_fields.update({
                    "distance",
                    "unit",
                })

        # Absolute location

        elif self.type == "located_in":

            if not self.source or not self.location:

                raise ValueError(
                    "located_in requires "
                    "source and location."
                )

            allowed_fields.update({
                "source",
                "location",
            })

        # Central location

        elif self.type == "central":

            if not self.source:

                raise ValueError(
                    "central requires source."
                )

            allowed_fields.add("source")

        # Between relationship

        elif self.type == "between":

            if (
                not self.source
                or self.targets is None
                or len(self.targets) != 2
            ):

                raise ValueError(
                    "between requires source "
                    "and exactly two targets."
                )

            allowed_fields.update({
                "source",
                "targets",
                "axis",
            })

        # Ordered sequence

        elif self.type == "ordered_sequence":

            if (
                self.rooms is None
                or len(self.rooms) < 2
            ):

                raise ValueError(
                    "ordered_sequence requires "
                    "at least two rooms."
                )

            if self.direction is None:

                raise ValueError(
                    "ordered_sequence requires direction."
                )

            allowed_fields.update({
                "rooms",
                "direction",
                "location",
            })

        # Reject irrelevant fields

        supplied_fields = {
            name
            for name in type(self).model_fields
            if getattr(self, name) is not None
        }

        unexpected = supplied_fields - allowed_fields

        if unexpected:

            raise ValueError(
                f"Unexpected fields for {self.type}: "
                f"{sorted(unexpected)}"
            )

        if (
            self.unit is not None
            and self.distance is None
        ):

            raise ValueError(
                "Distance unit requires a distance."
            )

        if (
            self.priority == "hard"
            and self.weight is not None
        ):

            raise ValueError(
                "Hard constraints cannot have weights."
            )

        return self


# ============================================================
# 10. COMPLETE ARCHITECTURAL SPECIFICATION
# ============================================================

class ArchitecturalSpecificationSchema(StrictSchema):

    plot: PlotSchema

    building: BuildingSchema = Field(
        default_factory=BuildingSchema
    )

    house_type: Optional[str] = None

    rooms: list[RoomSchema] = Field(
        min_length=1
    )

    relationships: list[RelationshipSchema] = Field(
        default_factory=list
    )


# ============================================================
# 11. COMPLETE GEMINI RESPONSE SCHEMA
# ============================================================

class GeminiParserResponseSchema(StrictSchema):

    parser_version: Literal["2.0"] = "2.0"

    status: ParserStatus

    specification: Optional[
        ArchitecturalSpecificationSchema
    ] = None

    questions: list[str] = Field(
        default_factory=list
    )

    unsupported_requirements: list[str] = Field(
        default_factory=list
    )

    warnings: list[str] = Field(
        default_factory=list
    )

    assumptions: list[str] = Field(
        default_factory=list
    )

    error: Optional[str] = None

    @model_validator(mode="after")
    def validate_response_status(self):

        if self.status == "success":

            if self.specification is None:

                raise ValueError(
                    "Success requires a specification."
                )

            if (
                self.questions
                or self.unsupported_requirements
                or self.error is not None
            ):

                raise ValueError(
                    "Success cannot contain unresolved "
                    "questions, unsupported requirements "
                    "or errors."
                )

        else:

            if self.specification is not None:

                raise ValueError(
                    "Only successful responses may "
                    "contain a specification."
                )

        if self.status == "clarification_required":

            if not self.questions:

                raise ValueError(
                    "Clarification requires questions."
                )

        if self.status == "unsupported":

            if not self.unsupported_requirements:

                raise ValueError(
                    "Unsupported responses require reasons."
                )

        if self.status == "error":

            if not self.error or not self.error.strip():

                raise ValueError(
                    "Error responses require a message."
                )

        return self


# ============================================================
# 12. SCHEMA HELPER FUNCTIONS
# ============================================================

def get_gemini_response_json_schema():

    return (
        GeminiParserResponseSchema.model_json_schema()
    )


def validate_gemini_response_structure(response):

    if isinstance(response, str):

        validated = (
            GeminiParserResponseSchema
            .model_validate_json(response)
        )

    elif isinstance(response, dict):

        validated = (
            GeminiParserResponseSchema
            .model_validate(response)
        )

    else:

        raise ValueError(
            "Gemini response must be "
            "a JSON string or dictionary."
        )

    result = validated.model_dump(
        mode="json",
        exclude_none=True,
    )

    # Preserve the standard top-level response contract.

    result.setdefault("specification", None)

    result.setdefault("error", None)

    return result
