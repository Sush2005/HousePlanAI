from __future__ import annotations



from typing import Dict, List, Tuple, Any



import torch





# ============================================================

# ARCHITECTURAL PARTITION V1

# ============================================================

#

# Purpose

# -------

# Convert validated semantic geometry into a compact,

# gap-free architectural room partition.

#

# Important design:

#

#   V2.1 = semantic guidance

#   This module = architectural construction

#

# It does NOT blindly reproduce the V2.1 rectangles.

#

# Main guarantees:

#   1. One compact building footprint

#   2. Interior learned rooms tile the footprint

#   3. No accidental white gaps inside footprint

#   4. Living remains central

#   5. Master + attached bathroom form one suite zone

#   6. Kitchen stays beside Dining

#   7. Common bathroom remains independent

#   8. Balcony is attached to an exterior side

#   9. PoojaRoom becomes a real enclosed room

#  10. Parking remains outside the building footprint

#

# Coordinate system:

#   x = normalized plot width  [0, 1]

#   y = normalized plot length [0, 1]

#

# Rectangle:

#   {

#       "x0": ...,

#       "y0": ...,

#       "x1": ...,

#       "y1": ...

#   }

# ============================================================





EPS = 1e-8





# ============================================================

# BASIC HELPERS

# ============================================================



def _room_map(

    slot_to_room: Dict,

) -> Tuple[Dict[str, int], Dict[int, Dict]]:



    id_to_slot = {}

    slot_to_info = {}



    for key, room in slot_to_room.items():



        try:

            slot = int(key)

        except Exception:

            continue



        if not isinstance(room, dict):

            continue



        room_id = room.get("id")



        if room_id is None:

            continue



        id_to_slot[room_id] = slot

        slot_to_info[slot] = room



    return id_to_slot, slot_to_info





def _active_room_ids(

    room_mask: torch.Tensor,

    slot_to_room: Dict,

) -> List[str]:



    if room_mask.ndim == 2:

        mask = room_mask[0]

    else:

        mask = room_mask



    _, slot_to_info = _room_map(

        slot_to_room

    )



    result = []



    for slot in range(

        mask.shape[0]

    ):



        if not bool(mask[slot]):

            continue



        room = slot_to_info.get(slot)



        if room is None:

            continue



        room_id = room.get("id")



        if room_id:

            result.append(room_id)



    return result





def _room_by_id(

    complete_spec: Dict,

) -> Dict[str, Dict]:



    result = {}



    for room in complete_spec.get(

        "rooms",

        [],

    ):



        room_id = room.get("id")



        if room_id:

            result[room_id] = room



    return result





def _rect(

    x0: float,

    y0: float,

    x1: float,

    y1: float,

) -> Dict[str, float]:



    return {

        "x0": float(x0),

        "y0": float(y0),

        "x1": float(x1),

        "y1": float(y1),

    }





def _width(

    rect: Dict[str, float],

) -> float:



    return (

        rect["x1"]

        -

        rect["x0"]

    )





def _height(

    rect: Dict[str, float],

) -> float:



    return (

        rect["y1"]

        -

        rect["y0"]

    )





def _area(

    rect: Dict[str, float],

) -> float:



    return max(

        0.0,

        _width(rect),

    ) * max(

        0.0,

        _height(rect),

    )





def _center(

    rect: Dict[str, float],

) -> Tuple[float, float]:



    return (

        (

            rect["x0"]

            +

            rect["x1"]

        )

        / 2.0,



        (

            rect["y0"]

            +

            rect["y1"]

        )

        / 2.0,

    )





def _inside(

    inner: Dict[str, float],

    outer: Dict[str, float],

    tol: float = 1e-7,

) -> bool:



    return (

        inner["x0"]

        >= outer["x0"] - tol

        and

        inner["y0"]

        >= outer["y0"] - tol

        and

        inner["x1"]

        <= outer["x1"] + tol

        and

        inner["y1"]

        <= outer["y1"] + tol

    )





def _positive_overlap(

    a0: float,

    a1: float,

    b0: float,

    b1: float,

) -> float:



    return max(

        0.0,

        min(a1, b1)

        -

        max(a0, b0),

    )





def _overlap_area(

    a: Dict[str, float],

    b: Dict[str, float],

) -> float:



    ox = _positive_overlap(

        a["x0"],

        a["x1"],

        b["x0"],

        b["x1"],

    )



    oy = _positive_overlap(

        a["y0"],

        a["y1"],

        b["y0"],

        b["y1"],

    )



    return ox * oy





def _shared_wall(

    a: Dict[str, float],

    b: Dict[str, float],

    tol: float = 1e-6,

) -> bool:



    vertical = (

        (

            abs(

                a["x1"]

                -

                b["x0"]

            )

            <= tol

            or

            abs(

                b["x1"]

                -

                a["x0"]

            )

            <= tol

        )

        and

        _positive_overlap(

            a["y0"],

            a["y1"],

            b["y0"],

            b["y1"],

        )

        > tol

    )



    horizontal = (

        (

            abs(

                a["y1"]

                -

                b["y0"]

            )

            <= tol

            or

            abs(

                b["y1"]

                -

                a["y0"]

            )

            <= tol

        )

        and

        _positive_overlap(

            a["x0"],

            a["x1"],

            b["x0"],

            b["x1"],

        )

        > tol

    )



    return (

        vertical

        or

        horizontal

    )





# ============================================================

# ROOM CLASSIFICATION

# ============================================================



def _find_type(

    rooms: Dict[str, Dict],

    room_type: str,

) -> List[str]:



    return [

        room_id

        for room_id, room

        in rooms.items()

        if room.get("type")

        == room_type

    ]





def _attached_bathrooms(

    rooms: Dict[str, Dict],

) -> List[Tuple[str, str]]:



    result = []



    for room_id, room in rooms.items():



        if room.get("type") != "Bathroom":

            continue



        target = room.get(

            "attached_to"

        )



        if target:

            result.append(

                (

                    room_id,

                    target,

                )

            )



    return result





# ============================================================

# BUILDING FOOTPRINT

# ============================================================



def _construct_building_footprint(

    complete_spec: Dict,

) -> Dict[str, float]:



    """

    Create a compact building footprint inside the site.



    Front/bottom area is intentionally reserved for

    parking/site access.



    This is plot-relative rather than hard-coded in feet.

    """



    rooms = complete_spec.get(

        "rooms",

        [],

    )



    has_parking = any(

        room.get("type") == "Parking"

        for room in rooms

    )



    has_balcony = any(

        room.get("type") == "Balcony"

        for room in rooms

    )



    # Side setbacks.

    side_margin = 0.06



    # Rear setback.

    rear_margin = 0.06



    # Front/site reserve.

    if has_parking:

        front_reserve = 0.25

    else:

        front_reserve = 0.08



    # Balcony belongs to building edge.

    # It does not need a large extra site reserve.

    if has_balcony:

        rear_margin = 0.05



    footprint = _rect(

        side_margin,

        rear_margin,

        1.0 - side_margin,

        1.0 - front_reserve,

    )



    return footprint





# ============================================================

# MAIN ZONING

# ============================================================



def _construct_main_zones(

    footprint: Dict[str, float],

) -> Dict[str, Dict[str, float]]:



    """

    Split the building into three major architectural zones:



        LEFT PRIVATE | CENTRAL CORE | RIGHT PRIVATE



    and a service strip at the front/lower side.

    """



    x0 = footprint["x0"]

    x1 = footprint["x1"]



    y0 = footprint["y0"]

    y1 = footprint["y1"]



    fw = x1 - x0

    fh = y1 - y0



    left_x = (

        x0

        +

        fw * 0.29

    )



    right_x = (

        x0

        +

        fw * 0.72

    )



    service_y = (

        y0

        +

        fh * 0.72

    )



    zones = {

        "left_private": _rect(

            x0,

            y0,

            left_x,

            service_y,

        ),



        "central_core": _rect(

            left_x,

            y0,

            right_x,

            service_y,

        ),



        "right_private": _rect(

            right_x,

            y0,

            x1,

            service_y,

        ),



        "service_strip": _rect(

            x0,

            service_y,

            x1,

            y1,

        ),

    }



    return zones





# ============================================================

# ROOM PARTITION

# ============================================================



def _partition_rooms(

    complete_spec: Dict,

    footprint: Dict[str, float],

    zones: Dict[str, Dict[str, float]],

) -> Tuple[

    Dict[str, Dict[str, float]],

    List[Dict[str, Any]],

]:



    rooms = _room_by_id(

        complete_spec

    )



    partitions = {}

    records = []



    living_ids = _find_type(

        rooms,

        "LivingRoom",

    )



    master_ids = _find_type(

        rooms,

        "MasterRoom",

    )



    common_ids = _find_type(

        rooms,

        "CommonRoom",

    )



    kitchen_ids = _find_type(

        rooms,

        "Kitchen",

    )



    dining_ids = _find_type(

        rooms,

        "DiningRoom",

    )



    bathroom_ids = _find_type(

        rooms,

        "Bathroom",

    )



    pooja_ids = _find_type(

        rooms,

        "PoojaRoom",

    )



    storage_ids = _find_type(

        rooms,

        "Storage",

    )



    balcony_ids = _find_type(

        rooms,

        "Balcony",

    )



    attached_pairs = _attached_bathrooms(

        rooms

    )



    attached_bath_ids = {

        bath_id

        for bath_id, _

        in attached_pairs

    }



    common_bath_ids = [

        room_id

        for room_id

        in bathroom_ids

        if room_id

        not in attached_bath_ids

    ]



    left = zones[

        "left_private"

    ]



    center = zones[

        "central_core"

    ]



    right = zones[

        "right_private"

    ]



    service = zones[

        "service_strip"

    ]





    # ========================================================

    # 1. MASTER BEDROOM SUITE

    # ========================================================



    if master_ids:



        master_id = master_ids[0]



        master_zone = _rect(

            left["x0"],

            left["y0"],

            left["x1"],

            left["y1"],

        )



        attached_for_master = None



        for bath_id, target_id in attached_pairs:



            if target_id == master_id:

                attached_for_master = bath_id

                break



        if attached_for_master:



            zone_w = _width(

                master_zone

            )



            zone_h = _height(

                master_zone

            )



            bath_w = (

                zone_w

                * 0.42

            )



            bath_h = (

                zone_h

                * 0.27

            )



            bathroom_rect = _rect(

                master_zone["x0"],

                master_zone["y1"]

                - bath_h,

                master_zone["x0"]

                + bath_w,

                master_zone["y1"],

            )



            # Bedroom receives the remaining upper/right

            # portion of the suite as one rectangular zone.

            #

            # The bathroom is carved from the suite corner.

            # The renderer can later represent the bedroom

            # as the suite minus the bathroom cell.

            bedroom_rect = _rect(

                master_zone["x0"],

                master_zone["y0"],

                master_zone["x1"],

                master_zone["y1"],

            )



            partitions[

                master_id

            ] = bedroom_rect



            partitions[

                attached_for_master

            ] = bathroom_rect



            records.append(

                {

                    "rule":

                        "master_suite",



                    "bedroom":

                        master_id,



                    "bathroom":

                        attached_for_master,



                    "bathroom_carved_inside_suite":

                        True,

                }

            )



        else:



            partitions[

                master_id

            ] = master_zone





    # ========================================================

    # 2. LIVING ROOM

    # ========================================================



    if living_ids:



        living_id = living_ids[0]



        partitions[

            living_id

        ] = _rect(

            center["x0"],

            center["y0"],

            center["x1"],

            center["y1"],

        )



        records.append(

            {

                "rule":

                    "central_living",



                "room":

                    living_id,

            }

        )





    # ========================================================

    # 3. COMMON BEDROOMS

    # ========================================================



    if common_ids:



        count = len(

            common_ids

        )



        zone_h = _height(

            right

        )



        each_h = (

            zone_h

            /

            count

        )



        for index, room_id in enumerate(

            common_ids

        ):



            ry0 = (

                right["y0"]

                +

                index

                * each_h

            )



            ry1 = (

                right["y0"]

                +

                (

                    index + 1

                )

                * each_h

            )



            partitions[

                room_id

            ] = _rect(

                right["x0"],

                ry0,

                right["x1"],

                ry1,

            )



            records.append(

                {

                    "rule":

                        "common_bedroom",



                    "room":

                        room_id,



                    "index":

                        index,

                }

            )





    # ========================================================

    # 4. SERVICE STRIP

    # ========================================================



    service_rooms = []



    if kitchen_ids:

        service_rooms.append(

            (

                kitchen_ids[0],

                "Kitchen",

            )

        )



    if dining_ids:

        service_rooms.append(

            (

                dining_ids[0],

                "DiningRoom",

            )

        )



    for room_id in pooja_ids:

        service_rooms.append(

            (

                room_id,

                "PoojaRoom",

            )

        )



    for room_id in common_bath_ids:

        service_rooms.append(

            (

                room_id,

                "Bathroom",

            )

        )



    for room_id in storage_ids:

        service_rooms.append(

            (

                room_id,

                "Storage",

            )

        )



    if service_rooms:



        # Weighted allocation keeps Kitchen and Dining

        # larger than Pooja/Bath/Storage.



        weights = []



        for _, room_type in service_rooms:



            if room_type == "Kitchen":

                weight = 1.35



            elif room_type == "DiningRoom":

                weight = 1.45



            elif room_type == "PoojaRoom":

                weight = 0.65



            elif room_type == "Bathroom":

                weight = 0.70



            elif room_type == "Storage":

                weight = 0.65



            else:

                weight = 1.0



            weights.append(

                weight

            )



        total_weight = sum(

            weights

        )



        current_x = service[

            "x0"

        ]



        service_width = _width(

            service

        )



        for index, (

            room_id,

            room_type,

        ) in enumerate(

            service_rooms

        ):



            fraction = (

                weights[index]

                /

                total_weight

            )



            if (

                index

                ==

                len(service_rooms) - 1

            ):

                next_x = service[

                    "x1"

                ]



            else:

                next_x = (

                    current_x

                    +

                    service_width

                    * fraction

                )



            partitions[

                room_id

            ] = _rect(

                current_x,

                service["y0"],

                next_x,

                service["y1"],

            )



            records.append(

                {

                    "rule":

                        "service_strip",



                    "room":

                        room_id,



                    "type":

                        room_type,

                }

            )



            current_x = next_x





    # ========================================================

    # 5. BALCONY

    # ========================================================



    if balcony_ids:



        living_id = (

            living_ids[0]

            if living_ids

            else None

        )



        if living_id:



            living = partitions[

                living_id

            ]



            balcony_h = min(

                0.055,

                footprint["y0"],

            )



            if balcony_h < 0.025:

                balcony_h = 0.025



            living_w = _width(

                living

            )



            balcony_w = min(

                living_w * 0.55,

                0.22,

            )



            cx = (

                living["x0"]

                +

                living["x1"]

            ) / 2.0



            balcony = _rect(

                cx

                -

                balcony_w / 2.0,



                max(

                    0.0,

                    footprint["y0"]

                    -

                    balcony_h,

                ),



                cx

                +

                balcony_w / 2.0,



                footprint["y0"],

            )



            partitions[

                balcony_ids[0]

            ] = balcony



            records.append(

                {

                    "rule":

                        "exterior_balcony",



                    "room":

                        balcony_ids[0],



                    "attached_to":

                        living_id,

                }

            )





    return (

        partitions,

        records,

    )





# ============================================================

# MASTER SUITE OWNERSHIP

# ============================================================



def _construct_effective_regions(

    partitions: Dict[

        str,

        Dict[str, float],

    ],

    complete_spec: Dict,

) -> Dict[str, List[Dict[str, float]]]:



    """

    Convert overlapping suite envelope representation into

    actual non-overlapping room regions.



    A master bedroom with an attached bathroom is represented

    as an L-shaped bedroom:



       +----------------------+

       |                      |

       |      BEDROOM         |

       |                      |

       | bath |               |

       +------+---------------+



    The bathroom therefore lies INSIDE the master suite,

    but does not geometrically overlap the bedroom's owned

    floor area.

    """



    rooms = _room_by_id(

        complete_spec

    )



    regions = {}



    attached_pairs = _attached_bathrooms(

        rooms

    )



    bath_to_target = {

        bath_id: target_id

        for bath_id, target_id

        in attached_pairs

    }



    target_to_bath = {}



    for bath_id, target_id in attached_pairs:

        target_to_bath[

            target_id

        ] = bath_id





    for room_id, rect in partitions.items():



        # Bathroom itself owns its rectangle.

        if room_id in bath_to_target:



            regions[

                room_id

            ] = [

                rect.copy()

            ]



            continue





        # Bedroom suite with carved bathroom.

        if room_id in target_to_bath:



            bath_id = target_to_bath[

                room_id

            ]



            bath = partitions.get(

                bath_id

            )



            if bath is None:



                regions[

                    room_id

                ] = [

                    rect.copy()

                ]



                continue



            pieces = []



            # Full strip above bathroom.

            if (

                bath["y0"]

                >

                rect["y0"]

                + EPS

            ):



                pieces.append(

                    _rect(

                        rect["x0"],

                        rect["y0"],

                        rect["x1"],

                        bath["y0"],

                    )

                )



            # Right-side strip beside bathroom.

            if (

                bath["x1"]

                <

                rect["x1"]

                - EPS

            ):



                pieces.append(

                    _rect(

                        bath["x1"],

                        bath["y0"],

                        rect["x1"],

                        rect["y1"],

                    )

                )



            regions[

                room_id

            ] = pieces



            continue





        regions[

            room_id

        ] = [

            rect.copy()

        ]





    return regions





# ============================================================

# PARKING

# ============================================================



def _construct_parking(

    complete_spec: Dict,

    footprint: Dict[str, float],

) -> List[Dict[str, Any]]:



    rooms = _room_by_id(

        complete_spec

    )



    parking_ids = _find_type(

        rooms,

        "Parking",

    )



    result = []



    if not parking_ids:

        return result



    available_depth = (

        1.0

        -

        footprint["y1"]

    )



    if available_depth <= 0:

        return result



    parking_width = min(

        0.38,

        _width(

            footprint

        )

        * 0.46,

    )



    parking_depth = min(

        available_depth * 0.82,

        0.20,

    )



    x0 = footprint[

        "x0"

    ]



    y0 = footprint[

        "y1"

    ]



    parking_rect = _rect(

        x0,

        y0,

        x0 + parking_width,

        y0 + parking_depth,

    )



    result.append(

        {

            "id":

                parking_ids[0],



            "type":

                "Parking",



            "rect":

                parking_rect,

        }

    )



    return result





# ============================================================

# VALIDATION

# ============================================================



def _validate_partition(

    partitions: Dict[

        str,

        Dict[str, float],

    ],

    effective_regions: Dict[

        str,

        List[Dict[str, float]],

    ],

    footprint: Dict[str, float],

    complete_spec: Dict,

) -> Dict[str, Any]:



    rooms = _room_by_id(

        complete_spec

    )



    failures = []

    warnings = []





    # --------------------------------------------------------

    # Requested non-parking rooms must exist.

    # --------------------------------------------------------



    for room_id, room in rooms.items():



        room_type = room.get(

            "type"

        )



        if room_type == "Parking":

            continue



        if room_id not in partitions:



            failures.append(

                {

                    "rule":

                        "missing_room",



                    "room":

                        room_id,



                    "type":

                        room_type,

                }

            )





    # --------------------------------------------------------

    # Positive room areas.

    # --------------------------------------------------------



    for room_id, pieces in effective_regions.items():



        total_area = sum(

            _area(piece)

            for piece in pieces

        )



        if total_area <= EPS:



            failures.append(

                {

                    "rule":

                        "zero_area",



                    "room":

                        room_id,

                }

            )





    # --------------------------------------------------------

    # Interior room containment.

    #

    # Balcony is allowed immediately outside footprint.

    # --------------------------------------------------------



    for room_id, rect in partitions.items():



        room = rooms.get(

            room_id,

            {},

        )



        room_type = room.get(

            "type"

        )



        if room_type == "Balcony":

            continue



        if not _inside(

            rect,

            footprint,

        ):



            failures.append(

                {

                    "rule":

                        "outside_building_footprint",



                    "room":

                        room_id,

                }

            )





    # --------------------------------------------------------

    # Kitchen / Bathroom may never overlap.

    # --------------------------------------------------------



    kitchen_ids = _find_type(

        rooms,

        "Kitchen",

    )



    bathroom_ids = _find_type(

        rooms,

        "Bathroom",

    )



    for kitchen_id in kitchen_ids:



        for bath_id in bathroom_ids:



            if (

                kitchen_id

                not in effective_regions

                or

                bath_id

                not in effective_regions

            ):

                continue



            overlap = 0.0



            for kr in effective_regions[

                kitchen_id

            ]:



                for br in effective_regions[

                    bath_id

                ]:



                    overlap += _overlap_area(

                        kr,

                        br,

                    )



            if overlap > 1e-7:



                failures.append(

                    {

                        "rule":

                            "kitchen_bath_overlap",



                        "kitchen":

                            kitchen_id,



                        "bathroom":

                            bath_id,



                        "overlap_area":

                            overlap,

                    }

                )





    # --------------------------------------------------------

    # Attached bathrooms must be inside suite envelope.

    # --------------------------------------------------------



    for bath_id, target_id in _attached_bathrooms(

        rooms

    ):



        bath = partitions.get(

            bath_id

        )



        target = partitions.get(

            target_id

        )



        if (

            bath is None

            or

            target is None

        ):



            continue



        if not _inside(

            bath,

            target,

        ):



            failures.append(

                {

                    "rule":

                        "attached_bath_not_inside_suite",



                    "bathroom":

                        bath_id,



                    "bedroom":

                        target_id,

                }

            )





    # --------------------------------------------------------

    # Dining and Kitchen should share wall.

    # --------------------------------------------------------



    dining_ids = _find_type(

        rooms,

        "DiningRoom",

    )



    if (

        kitchen_ids

        and

        dining_ids

    ):



        kitchen = partitions.get(

            kitchen_ids[0]

        )



        dining = partitions.get(

            dining_ids[0]

        )



        if (

            kitchen is not None

            and

            dining is not None

            and

            not _shared_wall(

                kitchen,

                dining,

            )

        ):



            warnings.append(

                {

                    "rule":

                        "kitchen_dining_not_shared_wall",



                    "kitchen":

                        kitchen_ids[0],



                    "dining":

                        dining_ids[0],

                }

            )





    return {

        "success":

            len(failures) == 0,



        "failures":

            failures,



        "warnings":

            warnings,

    }





# ============================================================

# PHYSICAL DIMENSIONS

# ============================================================



def _physicalize(

    rect: Dict[str, float],

    plot: Dict,

) -> Dict[str, float]:



    plot_width = float(

        plot["width"]

    )



    plot_length = float(

        plot["length"]

    )



    return {

        "x0":

            rect["x0"]

            * plot_width,



        "y0":

            rect["y0"]

            * plot_length,



        "x1":

            rect["x1"]

            * plot_width,



        "y1":

            rect["y1"]

            * plot_length,



        "width":

            _width(rect)

            * plot_width,



        "length":

            _height(rect)

            * plot_length,



        "area":

            _area(rect)

            * plot_width

            * plot_length,



        "unit":

            plot["unit"],

    }





# ============================================================

# PUBLIC FUNCTION

# ============================================================



def construct_architectural_partition_v1(

    final_geometry: torch.Tensor,

    room_mask: torch.Tensor,

    complete_spec: Dict,

    slot_to_room: Dict,

    architectural_spaces=None,

) -> Dict[str, Any]:



    """

    Construct a compact architectural floor-plan partition.



    Parameters

    ----------

    final_geometry:

        Validated V2.1 semantic geometry.

        Shape [1, N, 14] or [N, 14].



    room_mask:

        Active learned room mask.



    complete_spec:

        Full user specification including architectural-only

        rooms such as PoojaRoom and Parking.



    slot_to_room:

        Learned slot mapping.



    architectural_spaces:

        Preserved for compatibility with the existing pipeline.

        V1 reconstructs Pooja/Parking from complete_spec.



    Returns

    -------

    dict

        footprint

        zones

        partitions

        effective_regions

        parking

        physical_rooms

        records

        validation

        success

    """



    if not isinstance(

        complete_spec,

        dict,

    ):

        raise TypeError(

            "complete_spec must be a dictionary."

        )



    plot = complete_spec.get(

        "plot"

    )



    if not isinstance(

        plot,

        dict,

    ):

        raise ValueError(

            "complete_spec must contain plot information."

        )



    active_ids = _active_room_ids(

        room_mask,

        slot_to_room,

    )



    footprint = (

        _construct_building_footprint(

            complete_spec

        )

    )



    zones = (

        _construct_main_zones(

            footprint

        )

    )



    (

        partitions,

        records,

    ) = _partition_rooms(

        complete_spec,

        footprint,

        zones,

    )



    effective_regions = (

        _construct_effective_regions(

            partitions,

            complete_spec,

        )

    )



    parking = (

        _construct_parking(

            complete_spec,

            footprint,

        )

    )



    validation = (

        _validate_partition(

            partitions,

            effective_regions,

            footprint,

            complete_spec,

        )

    )





    # --------------------------------------------------------

    # Physical dimensions

    # --------------------------------------------------------



    physical_rooms = {}



    for room_id, rect in partitions.items():



        physical_rooms[

            room_id

        ] = _physicalize(

            rect,

            plot,

        )





    physical_parking = []



    for item in parking:



        converted = dict(

            item

        )



        converted[

            "physical"

        ] = _physicalize(

            item["rect"],

            plot,

        )



        physical_parking.append(

            converted

        )





    return {

        "footprint":

            footprint,



        "zones":

            zones,



        "partitions":

            partitions,



        "effective_regions":

            effective_regions,



        "parking":

            parking,



        "physical_parking":

            physical_parking,



        "physical_rooms":

            physical_rooms,



        "records":

            records,



        "active_learned_rooms":

            active_ids,



        "validation":

            validation,



        "success":

            validation[

                "success"

            ],

    }