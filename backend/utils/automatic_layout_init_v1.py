
import math
import numpy as np
import torch


# ============================================================
# CONSTANTS
# ============================================================

ROOM_TYPES_V2 = [
    "LivingRoom",
    "MasterRoom",
    "Kitchen",
    "Bathroom",
    "CommonRoom",
    "Balcony",
    "DiningRoom",
    "Storage",
]


ROOM_TYPE_TO_INDEX = {
    room_type: index
    for index, room_type
    in enumerate(ROOM_TYPES_V2)
}


MAX_ROOMS = 12
VECTOR_DIM = 14


SIZE_TO_PERCENTILE = {
    "small": "p25",
    "medium": "median",
    "large": "p75",
}


# ============================================================
# GEOMETRY HELPERS
# ============================================================

def _rect_bounds(room):

    return (
        room["cx"] - room["width"] / 2.0,
        room["cy"] - room["height"] / 2.0,
        room["cx"] + room["width"] / 2.0,
        room["cy"] + room["height"] / 2.0,
    )


def _overlap_area(a, b):

    ax1, ay1, ax2, ay2 = _rect_bounds(a)
    bx1, by1, bx2, by2 = _rect_bounds(b)

    dx = max(
        0.0,
        min(ax2, bx2) - max(ax1, bx1)
    )

    dy = max(
        0.0,
        min(ay2, by2) - max(ay1, by1)
    )

    return dx * dy


def _rectangle_gap(a, b):

    ax1, ay1, ax2, ay2 = _rect_bounds(a)
    bx1, by1, bx2, by2 = _rect_bounds(b)

    dx = max(
        bx1 - ax2,
        ax1 - bx2,
        0.0,
    )

    dy = max(
        by1 - ay2,
        ay1 - by2,
        0.0,
    )

    return math.hypot(
        dx,
        dy,
    )


def _center_distance(
    room,
    target=(0.5, 0.5),
):

    return math.hypot(
        room["cx"] - target[0],
        room["cy"] - target[1],
    )


def _boundary_valid(
    room,
    margin,
):

    x1, y1, x2, y2 = (
        _rect_bounds(room)
    )

    return (
        x1 >= margin
        and
        y1 >= margin
        and
        x2 <= 1.0 - margin
        and
        y2 <= 1.0 - margin
    )


# ============================================================
# SPEC VALIDATION
# ============================================================

def validate_house_spec(
    house_spec,
):

    errors = []


    if not isinstance(
        house_spec,
        dict
    ):

        return [
            "house_spec must be a dictionary."
        ]


    rooms = house_spec.get(
        "rooms",
        []
    )

    relationships = house_spec.get(
        "relationships",
        []
    )


    if not isinstance(
        rooms,
        list
    ):

        errors.append(
            "'rooms' must be a list."
        )

        return errors


    # --------------------------------------------------------
    # ROOM COUNT
    # --------------------------------------------------------

    if len(rooms) == 0:

        errors.append(
            "At least one room is required."
        )


    if len(rooms) > MAX_ROOMS:

        errors.append(
            f"Maximum supported rooms = {MAX_ROOMS}; "
            f"received {len(rooms)}."
        )


    ids = []

    living_room_count = 0


    # --------------------------------------------------------
    # ROOM VALIDATION
    # --------------------------------------------------------

    for index, room in enumerate(
        rooms
    ):

        if not isinstance(
            room,
            dict
        ):

            errors.append(
                f"Room {index} is not a dictionary."
            )

            continue


        room_id = room.get(
            "id"
        )

        room_type = room.get(
            "type"
        )

        size = str(
            room.get(
                "size",
                "medium"
            )
        ).strip().lower()


        if not room_id:

            errors.append(
                f"Room {index} has no valid id."
            )

        else:

            ids.append(
                room_id
            )


        if room_type not in ROOM_TYPES_V2:

            errors.append(
                f"Room '{room_id}' has unsupported "
                f"type '{room_type}'."
            )


        if room_type == "LivingRoom":

            living_room_count += 1


        if size not in SIZE_TO_PERCENTILE:

            errors.append(
                f"Room '{room_id}' has unsupported "
                f"size '{size}'."
            )


    # --------------------------------------------------------
    # EXACTLY ONE LIVING ROOM
    #
    # Required because downstream entrance construction uses
    # the LivingRoom as the exterior-entry room.
    # --------------------------------------------------------

    if living_room_count != 1:

        errors.append(
            "Exactly one LivingRoom is required; "
            f"received {living_room_count}."
        )


    # --------------------------------------------------------
    # UNIQUE ROOM IDS
    # --------------------------------------------------------

    if len(ids) != len(set(ids)):

        errors.append(
            "Room IDs must be unique."
        )


    valid_ids = set(
        ids
    )


    supported_relations = {
        "central",
        "near",
        "connected",
        "access",
    }


    # --------------------------------------------------------
    # RELATIONSHIP LIST
    # --------------------------------------------------------

    if not isinstance(
        relationships,
        list
    ):

        errors.append(
            "'relationships' must be a list."
        )

        return errors


    # --------------------------------------------------------
    # RELATIONSHIP VALIDATION
    # --------------------------------------------------------

    for index, rel in enumerate(
        relationships
    ):

        if not isinstance(
            rel,
            dict
        ):

            errors.append(
                f"Relationship {index} "
                f"is not a dictionary."
            )

            continue


        relation = str(
            rel.get(
                "relation",
                ""
            )
        ).strip().lower()


        room_a = rel.get(
            "room_a"
        )

        room_b = rel.get(
            "room_b"
        )


        if relation not in supported_relations:

            errors.append(
                f"Unsupported relationship "
                f"'{relation}'."
            )


        if room_a not in valid_ids:

            errors.append(
                f"Relationship {index} references "
                f"unknown room_a '{room_a}'."
            )


        # ----------------------------------------------------
        # CENTRAL
        #
        # Unary relationship:
        #
        # room_a = room to place centrally
        # room_b = None
        # ----------------------------------------------------

        if relation == "central":

            if room_b is not None:

                errors.append(
                    f"Relationship {index} is 'central' "
                    f"and therefore room_b must be None; "
                    f"received '{room_b}'."
                )


        # ----------------------------------------------------
        # BINARY RELATIONSHIPS
        #
        # near      = soft spatial preference
        # access    = hard user requirement
        # connected = hard user requirement
        # ----------------------------------------------------

        elif relation in {
            "near",
            "access",
            "connected",
        }:

            if room_b not in valid_ids:

                errors.append(
                    f"Relationship {index} references "
                    f"unknown room_b '{room_b}'."
                )


            if (
                room_a is not None
                and
                room_a == room_b
            ):

                errors.append(
                    f"Relationship {index} connects "
                    f"room '{room_a}' to itself."
                )


    return errors


def get_house_spec_warnings(
    house_spec,
):

    """
    Return non-fatal warnings for a house specification.

    Warnings never prevent Layout-Init generation.

    Current warning:
        The training dataset used for V2.1 contained
        houses with 4 to 8 active rooms.

        Layouts containing 9 to 12 rooms are supported by
        the 12-slot representation, but their room-count
        configuration is outside the observed training
        room-count range.
    """

    warnings = []


    if not isinstance(
        house_spec,
        dict
    ):

        return warnings


    rooms = house_spec.get(
        "rooms",
        []
    )


    if not isinstance(
        rooms,
        list
    ):

        return warnings


    room_count = len(
        rooms
    )


    if (
        room_count >= 9
        and
        room_count <= MAX_ROOMS
    ):

        warnings.append(
            f"House contains {room_count} rooms. "
            "The representation supports up to "
            f"{MAX_ROOMS} rooms, but the observed "
            "V2.1 training houses contained 4 to 8 "
            "active rooms. Treat this layout as "
            "outside the observed training room-count "
            "range."
        )


    return warnings


# ============================================================
# AUTOMATIC SIZE ASSIGNMENT
# ============================================================

def assign_room_sizes(
    house_spec,
    room_priors,
):

    sized_rooms = []


    for room in house_spec["rooms"]:

        room_id = room["id"]
        room_type = room["type"]

        size_label = str(
            room.get(
                "size",
                "medium"
            )
        ).strip().lower()


        if room_type not in room_priors:

            raise ValueError(
                f"No room prior for "
                f"'{room_type}'."
            )


        prior = room_priors[
            room_type
        ]


        percentile = (
            SIZE_TO_PERCENTILE[
                size_label
            ]
        )


        if percentile == "p25":

            width = float(
                prior["w_p25"]
            )

            height = float(
                prior["h_p25"]
            )


        elif percentile == "median":

            width = float(
                prior["w_median"]
            )

            height = float(
                prior["h_median"]
            )


        elif percentile == "p75":

            width = float(
                prior["w_p75"]
            )

            height = float(
                prior["h_p75"]
            )


        else:

            raise RuntimeError(
                "Unexpected size percentile."
            )


        width = max(
            0.02,
            min(
                width,
                0.95
            )
        )

        height = max(
            0.02,
            min(
                height,
                0.95
            )
        )


        sized_rooms.append({

            "id":
                room_id,

            "type":
                room_type,

            "size":
                size_label,

            "width":
                width,

            "height":
                height,

            "area":
                width * height,
        })


    return sized_rooms


# ============================================================
# RELATIONSHIP LOOKUP
# ============================================================

def _relationships_for(
    house_spec,
    room_id,
):

    output = []


    for rel in house_spec.get(
        "relationships",
        []
    ):

        a = rel["room_a"]

        b = rel.get(
            "room_b"
        )

        relation = (
            rel["relation"]
            .strip()
            .lower()
        )


        if a == room_id:

            output.append({
                "relation":
                    relation,

                "other":
                    b,
            })


        elif b == room_id:

            output.append({
                "relation":
                    relation,

                "other":
                    a,
            })


    return output


# ============================================================
# CANDIDATE SCORE
# ============================================================

def _score_candidate(
    candidate,
    placed,
    house_spec,
    room_id,
    boundary_margin,
    connected_target_gap,
    near_target_gap,
):

    if not _boundary_valid(
        candidate,
        boundary_margin,
    ):

        return float(
            "inf"
        )


    score = 0.0


    # --------------------------------------------------------
    # OVERLAP PENALTY
    # --------------------------------------------------------

    for other in placed.values():

        overlap = _overlap_area(
            candidate,
            other,
        )


        candidate_area = (
            candidate["width"]
            *
            candidate["height"]
        )


        other_area = (
            other["width"]
            *
            other["height"]
        )


        normalization = max(
            min(
                candidate_area,
                other_area,
            ),
            1e-9,
        )


        overlap_ratio = (
            overlap
            /
            normalization
        )


        score += (
            35.0
            *
            overlap_ratio
        )


    # --------------------------------------------------------
    # RELATIONSHIP PENALTIES
    # --------------------------------------------------------

    for rel in _relationships_for(
        house_spec,
        room_id,
    ):

        relation = (
            rel["relation"]
        )

        other_id = (
            rel["other"]
        )


        if relation == "central":

            score += (
                8.0
                *
                _center_distance(
                    candidate
                )
            )

            continue


        if (
            other_id is None
            or
            other_id not in placed
        ):

            continue


        other = placed[
            other_id
        ]


        gap = _rectangle_gap(
            candidate,
            other,
        )


        if relation in {
            "connected",
            "access",
        }:

            score += (
                18.0
                *
                abs(
                    gap
                    -
                    connected_target_gap
                )
            )


        elif relation == "near":

            score += (
                6.0
                *
                abs(
                    gap
                    -
                    near_target_gap
                )
            )


    # --------------------------------------------------------
    # WEAK COMPACTNESS
    # --------------------------------------------------------

    score += (
        0.20
        *
        _center_distance(
            candidate
        )
    )


    return score


# ============================================================
# AUTOMATIC PLACEMENT
# ============================================================

def place_rooms(
    house_spec,
    sized_rooms,
    grid_min=0.08,
    grid_max=0.92,
    grid_steps=43,
    boundary_margin=0.015,
    connected_target_gap=0.005,
    near_target_gap=0.06,
):

    grid_values = np.linspace(
        grid_min,
        grid_max,
        grid_steps,
    )


    central_ids = set()


    for rel in house_spec.get(
        "relationships",
        []
    ):

        if (
            rel["relation"]
            .strip()
            .lower()
            ==
            "central"
        ):

            central_ids.add(
                rel["room_a"]
            )


    # --------------------------------------------------------
    # Placement order:
    #
    # 1. central rooms
    # 2. larger rooms
    # 3. deterministic ID tie-break
    # --------------------------------------------------------

    placement_order = sorted(
        sized_rooms,

        key=lambda room: (

            0
            if room["id"] in central_ids
            else 1,

            -room["area"],

            room["id"],
        )
    )


    placed = {}


    for room in placement_order:

        room_id = room["id"]


        # ----------------------------------------------------
        # Exact plot center for central room when possible
        # ----------------------------------------------------

        if room_id in central_ids:

            candidate = dict(
                room
            )

            candidate["cx"] = 0.5
            candidate["cy"] = 0.5


            if _boundary_valid(
                candidate,
                boundary_margin,
            ):

                candidate[
                    "placement_score"
                ] = 0.0

                placed[
                    room_id
                ] = candidate

                continue


        # ----------------------------------------------------
        # Grid search
        # ----------------------------------------------------

        best_candidate = None
        best_key = None


        for cy in grid_values:

            for cx in grid_values:

                candidate = dict(
                    room
                )

                candidate["cx"] = float(
                    cx
                )

                candidate["cy"] = float(
                    cy
                )


                score = _score_candidate(
                    candidate=candidate,

                    placed=placed,

                    house_spec=house_spec,

                    room_id=room_id,

                    boundary_margin=
                        boundary_margin,

                    connected_target_gap=
                        connected_target_gap,

                    near_target_gap=
                        near_target_gap,
                )


                if not math.isfinite(
                    score
                ):

                    continue


                candidate_key = (

                    score,

                    _center_distance(
                        candidate
                    ),

                    candidate["cy"],

                    candidate["cx"],
                )


                if (
                    best_key is None
                    or
                    candidate_key
                    <
                    best_key
                ):

                    best_key = (
                        candidate_key
                    )

                    best_candidate = (
                        candidate
                    )


        if best_candidate is None:

            raise RuntimeError(
                f"No valid automatic placement "
                f"found for room '{room_id}'."
            )


        best_candidate[
            "placement_score"
        ] = float(
            best_key[0]
        )


        placed[
            room_id
        ] = (
            best_candidate
        )


    # Restore original specification order.
    return [
        placed[
            room["id"]
        ]
        for room in sized_rooms
    ]


# ============================================================
# 14D ENCODING
# ============================================================

def encode_layout_init(
    placed_rooms,
):

    if len(
        placed_rooms
    ) > MAX_ROOMS:

        raise ValueError(
            f"Maximum rooms = {MAX_ROOMS}."
        )


    layout_init = torch.zeros(
        (
            1,
            MAX_ROOMS,
            VECTOR_DIM,
        ),
        dtype=torch.float32,
    )


    room_mask = torch.zeros(
        (
            1,
            MAX_ROOMS,
        ),
        dtype=torch.float32,
    )


    slot_to_room = {}


    for slot, room in enumerate(
        placed_rooms
    ):

        room_type = (
            room["type"]
        )


        type_index = (
            ROOM_TYPE_TO_INDEX[
                room_type
            ]
        )


        # Geometry
        layout_init[
            0,
            slot,
            0
        ] = float(
            room["cx"]
        )

        layout_init[
            0,
            slot,
            1
        ] = float(
            room["cy"]
        )

        layout_init[
            0,
            slot,
            2
        ] = float(
            room["width"]
        )

        layout_init[
            0,
            slot,
            3
        ] = float(
            room["height"]
        )


        # Orientation
        layout_init[
            0,
            slot,
            4
        ] = 1.0

        layout_init[
            0,
            slot,
            5
        ] = 0.0


        # Room type
        layout_init[
            0,
            slot,
            6 + type_index
        ] = 1.0


        # Active mask
        room_mask[
            0,
            slot
        ] = 1.0


        slot_to_room[
            slot
        ] = {
            "id":
                room["id"],

            "type":
                room["type"],

            "size":
                room["size"],
        }


    return (
        layout_init,
        room_mask,
        slot_to_room,
    )


# ============================================================
# RELATIONSHIP AUDIT
# ============================================================

def audit_relationships(
    house_spec,
    placed_rooms,
):

    room_lookup = {
        room["id"]: room
        for room in placed_rooms
    }


    results = []


    for rel in house_spec.get(
        "relationships",
        []
    ):

        relation = (
            rel["relation"]
            .strip()
            .lower()
        )


        room_a_id = (
            rel["room_a"]
        )


        room_b_id = (
            rel.get(
                "room_b"
            )
        )


        room_a = (
            room_lookup[
                room_a_id
            ]
        )


        if relation == "central":

            value = (
                _center_distance(
                    room_a
                )
            )


        else:

            room_b = (
                room_lookup[
                    room_b_id
                ]
            )


            value = (
                _rectangle_gap(
                    room_a,
                    room_b
                )
            )


        results.append({
            "room_a":
                room_a_id,

            "relation":
                relation,

            "room_b":
                room_b_id,

            "value":
                float(value),
        })


    return results


# ============================================================
# FINAL VALIDATION
# ============================================================

def validate_generated_layout(
    layout_init,
    room_mask,
    placed_rooms,
):

    errors = []


    if tuple(
        layout_init.shape
    ) != (
        1,
        MAX_ROOMS,
        VECTOR_DIM,
    ):

        errors.append(
            "Invalid Layout-Init shape."
        )


    if tuple(
        room_mask.shape
    ) != (
        1,
        MAX_ROOMS,
    ):

        errors.append(
            "Invalid room-mask shape."
        )


    if not torch.isfinite(
        layout_init
    ).all():

        errors.append(
            "Layout contains non-finite values."
        )


    active_count = int(
        room_mask.sum().item()
    )


    if active_count != len(
        placed_rooms
    ):

        errors.append(
            "Active-room count mismatch."
        )


    for slot in range(
        active_count
    ):

        vec = layout_init[
            0,
            slot
        ]


        cx = float(vec[0])
        cy = float(vec[1])
        w = float(vec[2])
        h = float(vec[3])


        if (
            w < 0.02
            or
            h < 0.02
        ):

            errors.append(
                f"Slot {slot}: "
                f"room below minimum size."
            )


        if (
            cx - w / 2.0 < 0.0
            or
            cy - h / 2.0 < 0.0
            or
            cx + w / 2.0 > 1.0
            or
            cy + h / 2.0 > 1.0
        ):

            errors.append(
                f"Slot {slot}: "
                f"boundary violation."
            )


        semantics = vec[
            6:14
        ]


        if abs(
            float(
                semantics.sum()
            )
            -
            1.0
        ) > 1e-7:

            errors.append(
                f"Slot {slot}: "
                f"invalid room-type one-hot."
            )


    # Padding must be exact zero.
    if active_count < MAX_ROOMS:

        if not torch.all(
            layout_init[
                0,
                active_count:,
                :
            ]
            ==
            0.0
        ):

            errors.append(
                "Padding vectors are not zero."
            )


        if not torch.all(
            room_mask[
                0,
                active_count:
            ]
            ==
            0.0
        ):

            errors.append(
                "Padding mask is not zero."
            )


    return errors


# ============================================================
# MAIN PUBLIC FUNCTION
# ============================================================

def generate_layout_init(
    house_spec,
    room_priors,
):

    """
    Convert a validated structured house specification into
    a V2.1-compatible automatic Layout-Init.

    Returns a dictionary containing:
        layout_init
        room_mask
        slot_to_room
        sized_rooms
        placed_rooms
        relationship_audit
        validation_errors
        validation_warnings
    """


    # --------------------------------------------------------
    # 1. Validate specification
    # --------------------------------------------------------

    spec_errors = (
        validate_house_spec(
            house_spec
        )
    )


    if spec_errors:

        raise ValueError(
            "Invalid house specification:\n"
            +
            "\n".join(
                f"- {error}"
                for error in spec_errors
            )
        )


    # --------------------------------------------------------
    # 1B. Collect non-fatal specification warnings
    # --------------------------------------------------------

    validation_warnings = (
        get_house_spec_warnings(
            house_spec
        )
    )


    # --------------------------------------------------------
    # 2. Automatic room sizing
    # --------------------------------------------------------

    sized_rooms = (
        assign_room_sizes(
            house_spec,
            room_priors,
        )
    )


    # --------------------------------------------------------
    # 3. Automatic placement
    # --------------------------------------------------------

    placed_rooms = (
        place_rooms(
            house_spec,
            sized_rooms,
        )
    )


    # --------------------------------------------------------
    # 4. Encode V2.1 Layout-Init
    # --------------------------------------------------------

    (
        layout_init,
        room_mask,
        slot_to_room,
    ) = encode_layout_init(
        placed_rooms
    )


    # --------------------------------------------------------
    # 5. Relationship audit
    # --------------------------------------------------------

    relationship_audit = (
        audit_relationships(
            house_spec,
            placed_rooms,
        )
    )


    # --------------------------------------------------------
    # 6. Final generated-layout validation
    # --------------------------------------------------------

    validation_errors = (
        validate_generated_layout(
            layout_init,
            room_mask,
            placed_rooms,
        )
    )


    return {

        "layout_init":
            layout_init,

        "room_mask":
            room_mask,

        "slot_to_room":
            slot_to_room,

        "sized_rooms":
            sized_rooms,

        "placed_rooms":
            placed_rooms,

        "relationship_audit":
            relationship_audit,

        "validation_errors":
            validation_errors,

        "validation_warnings":
            validation_warnings,
    }
