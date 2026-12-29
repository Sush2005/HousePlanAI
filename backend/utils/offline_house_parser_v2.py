
import re

OFFLINE_PARSER_VERSION = "2.0"

# =========================================================
# 1. Constants
# =========================================================

NUMBER_WORDS = {
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
}

ROOM_ALIASES = {
    "MasterRoom": [
        "master bedroom",
        "master room",
        "primary bedroom",
    ],
    "CommonRoom": [
        "common bedroom",
        "guest bedroom",
        "children's bedroom",
        "kids bedroom",
        "bedroom",
    ],
    "LivingRoom": [
        "living room",
        "drawing room",
        "living hall",
        "hall",
    ],
    "Kitchen": [
        "kitchen",
    ],
    "Bathroom": [
        "attached master bathroom",
        "attached bathroom",
        "master bathroom",
        "common bathroom",
        "separate bathroom",
        "bathroom",
        "restroom",
        "toilet",
    ],
    "DiningRoom": [
        "dining room",
        "dining area",
        "dining",
    ],
    "Storage": [
        "storage room",
        "store room",
        "storage",
    ],
    "PoojaRoom": [
        "pooja room",
        "puja room",
        "prayer room",
    ],
    "Parking": [
        "car parking space",
        "car parking",
        "parking space",
        "parking",
        "garage",
    ],
    "Garden": [
        "garden area",
        "garden",
    ],
    "Balcony": [
        "balcony",
    ],
}

ROOM_ID_PREFIXES = {
    "MasterRoom": "master",
    "CommonRoom": "bedroom",
    "LivingRoom": "living",
    "Kitchen": "kitchen",
    "Bathroom": "bathroom",
    "DiningRoom": "dining",
    "Storage": "storage",
    "PoojaRoom": "pooja",
    "Parking": "parking",
    "Garden": "garden",
    "Balcony": "balcony",
}

DIRECTIONS = [
    "northeast",
    "northwest",
    "southeast",
    "southwest",
    "north",
    "south",
    "east",
    "west",
]

NUMBER_PATTERN = r"\d+(?:\.\d+)?"

UNIT_PATTERN = (
    r"feet|foot|ft|meters|metres|meter|metre|m"
)

DIMENSION_PATTERN = (
    rf"(?P<width>{NUMBER_PATTERN})"
    rf"\s*(?P<unit1>{UNIT_PATTERN})?"
    rf"\s*(?:by|x|\*)\s*"
    rf"(?P<length>{NUMBER_PATTERN})"
    rf"\s*(?P<unit2>{UNIT_PATTERN})?"
    rf"(?![a-z0-9.])"
)


# =========================================================
# 2. Text normalization
# =========================================================

def normalize_prompt(prompt):

    if not isinstance(prompt, str):
        raise ValueError("Prompt must be a string.")

    if not prompt.strip():
        raise ValueError("Prompt cannot be empty.")

    text = prompt.lower().strip()

    text = text.replace("×", "x")
    text = text.replace("–", "-")
    text = text.replace("—", "-")
    text = text.replace("’", "'")

    for word, number in NUMBER_WORDS.items():

        text = re.sub(
            rf"\b{word}\b",
            number,
            text,
        )

    for direction in [
        "north-east",
        "north-west",
        "south-east",
        "south-west",
    ]:

        text = text.replace(
            direction,
            direction.replace("-", ""),
        )

    text = re.sub(r"\s+", " ", text)

    return text


# =========================================================
# 3. Unit normalization
# =========================================================

def normalize_unit(unit):

    if unit is None:
        return None

    unit = unit.lower()

    if unit in {"feet", "foot", "ft"}:
        return "ft"

    if unit in {
        "meters",
        "metres",
        "meter",
        "metre",
        "m",
    }:
        return "m"

    raise ValueError(f"Unsupported unit: {unit}")


# =========================================================
# 4. Dimension extraction
# =========================================================

def extract_dimensions(text, default_unit=None):

    match = re.search(
        DIMENSION_PATTERN,
        text,
        flags=re.IGNORECASE,
    )

    if not match:
        return None

    width = float(match.group("width"))
    length = float(match.group("length"))

    unit1 = normalize_unit(match.group("unit1"))
    unit2 = normalize_unit(match.group("unit2"))

    if unit1 and unit2 and unit1 != unit2:
        raise ValueError(
            "Mixed dimension units require clarification."
        )

    unit = unit2 or unit1 or default_unit

    if width <= 0 or length <= 0:
        raise ValueError(
            "Dimensions must be greater than zero."
        )

    return {
        "width": width,
        "length": length,
        "unit": unit,
    }


# =========================================================
# 5. Plot extraction
# =========================================================

def extract_plot(text):

    patterns = [

        # Example: 40 by 50 feet plot
        (
            rf"(?P<dimensions>{DIMENSION_PATTERN})"
            r"\s*(?:rectangular\s+)?plot\b"
        ),

        # Example: plot measuring 40 by 50 feet
        (
            r"\bplot\s*"
            r"(?:measuring|of|size|dimensions|is|:)?"
            r"\s*"
            rf"(?P<dimensions>{DIMENSION_PATTERN})"
        ),
    ]

    for pattern in patterns:

        match = re.search(pattern, text)

        if match:

            return extract_dimensions(
                match.group("dimensions")
            )

    return None


# =========================================================
# 6. Facing direction extraction
# =========================================================

def extract_facing(text):

    direction_pattern = (
        r"north|south|east|west"
    )

    patterns = [
        rf"\b({direction_pattern})[\s-]*facing\b",
        rf"\bfacing\s+({direction_pattern})\b",
        rf"\broad\s+(?:is\s+)?"
        rf"(?:located\s+)?on\s+(?:the\s+)?"
        rf"({direction_pattern})(?:ern)?\s+side\b",
    ]

    matches = set()

    for pattern in patterns:

        for match in re.finditer(pattern, text):
            matches.add(match.group(1))

    if len(matches) > 1:
        raise ValueError(
            "Conflicting facing or road directions."
        )

    return next(iter(matches), None)


# =========================================================
# 7. House type extraction
# =========================================================

def extract_house_type(text):

    matches = re.findall(
        r"\b(\d+)\s*[- ]?\s*bhk\b",
        text,
    )

    unique = set(matches)

    if len(unique) > 1:
        raise ValueError(
            "Conflicting BHK requirements."
        )

    if not unique:
        return None

    return f"{next(iter(unique))}BHK"


# =========================================================
# 8. Room alias lookup
# =========================================================

def build_alias_lookup():

    lookup = {}

    for room_type, aliases in ROOM_ALIASES.items():

        for alias in aliases:
            lookup[alias] = room_type

    return lookup


ALIAS_LOOKUP = build_alias_lookup()

SORTED_ALIASES = sorted(
    ALIAS_LOOKUP,
    key=len,
    reverse=True,
)

ROOM_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(
        re.escape(alias)
        for alias in SORTED_ALIASES
    )
    + r")\b"
)


# =========================================================
# 9. Exclusion extraction
# =========================================================

def extract_excluded_room_types(text):

    excluded = set()

    pattern = (
        r"\b(?:do not include|don't include|"
        r"without|exclude|no)\s+"
        r"([^.;]+)"
    )

    for match in re.finditer(pattern, text):

        clause = match.group(1)

        # Avoid treating privacy statements as exclusions.
        if re.match(
            r"passing|going|walking|entering",
            clause,
        ):
            continue

        for room_match in ROOM_PATTERN.finditer(
            clause
        ):

            alias = room_match.group()

            excluded.add(ALIAS_LOOKUP[alias])

    return sorted(excluded)


# =========================================================
# 10. Dimension constraint mode
# =========================================================

def extract_dimension_mode(text):

    if re.search(
        r"\b(?:approximately|approx|around|"
        r"about|roughly|preferably)\b",
        text,
    ):
        return "preferred"

    if re.search(
        r"\b(?:at least|minimum)\b",
        text,
    ):
        return "minimum"

    if re.search(
        r"\b(?:at most|maximum|no more than)\b",
        text,
    ):
        return "maximum"

    return "exact"


# =========================================================
# 11. Room size extraction
# =========================================================

def extract_room_size(text):

    match = re.search(
        r"\b(small|medium|large)\b",
        text,
    )

    if match:
        return match.group(1)

    return None


# =========================================================
# 12. Extract room declaration candidates
# =========================================================

def extract_room_candidates(
    text,
    default_unit=None,
):

    candidates = []

    # Preserve decimal values while splitting sentences.
    clauses = re.split(
        r";|(?<!\d)\.(?!\d)|(?<=\d)\.(?=\s|$)",
        text,
    )

    for clause in clauses:

        clause = clause.strip()

        if not clause:
            continue

        # These clauses usually describe relationships,
        # rather than declare new rooms.
        if re.search(
            r"\b(?:must be accessible|"
            r"should be accessible|"
            r"main entrance|"
            r"do not include|"
            r"don't include|"
            r"preserve bedroom privacy)\b",
            clause,
        ):
            continue

        matches = list(
            ROOM_PATTERN.finditer(clause)
        )

        for index, match in enumerate(matches):

            alias = match.group()

            room_type = ALIAS_LOOKUP[alias]

            previous_end = (
                matches[index - 1].end()
                if index > 0
                else 0
            )

            next_start = (
                matches[index + 1].start()
                if index + 1 < len(matches)
                else len(clause)
            )

            before = clause[
                previous_end:match.start()
            ]

            after = clause[
                match.end():next_start
            ]

            # Avoid reference-only mentions such as
            # "near the kitchen" or "for the master bedroom".
            if re.search(
                r"\b(?:near|beside|next to|for|"
                r"from|to|behind|left of|right of)"
                r"\s+(?:the\s+)?$",
                before,
            ):
                continue

            # Ignore bedroom mentions in "2BHK house"
            # or other non-room contexts where possible.
            if re.search(
                r"\b(?:no|without|exclude)\s+"
                r"(?:a\s+|an\s+|the\s+)?$",
                before,
            ):
                continue

            dimensions = None

            # Example: living room measuring 15 by 16 ft
            after_match = re.match(
                r"\s*(?:measuring|of|sized|"
                r"with dimensions of|"
                r"exactly|approximately|"
                r"around|about|minimum|maximum|"
                r"at least|at most|\s)*"
                rf"{DIMENSION_PATTERN}",
                after,
            )

            if after_match:

                dimensions = extract_dimensions(
                    after_match.group(),
                    default_unit,
                )

                mode_text = after_match.group()

            else:

                # Example: 15 by 16 feet living room
                before_match = re.search(
                    rf"{DIMENSION_PATTERN}"
                    r"\s*(?:exactly|approximately|"
                    r"small|medium|large)?\s*$",
                    before,
                )

                if before_match:

                    dimensions = extract_dimensions(
                        before_match.group(),
                        default_unit,
                    )

                    mode_text = before

            if dimensions:

                dimensions["mode"] = (
                    extract_dimension_mode(mode_text)
                )

            size_match = re.search(
                r"\b(small|medium|large)\s*$",
                before,
            )

            size = (
                size_match.group(1)
                if size_match
                else None
            )

            count_match = re.search(
                r"\b(\d+)\s*$",
                before,
            )

            count = (
                int(count_match.group(1))
                if count_match
                else 1
            )

            candidates.append({
                "type": room_type,
                "alias": alias,
                "count": count,
                "dimensions": dimensions,
                "size": size,
                "attached": (
                    room_type == "Bathroom"
                    and "attached" in alias
                ),
                "source_text": (
                    before + alias + after
                ).strip(),
            })

    return candidates


# =========================================================
# 13. Convert candidates into room records
# =========================================================

def build_room_records(candidates, excluded_types):

    rooms = []
    counters = {}

    for candidate in candidates:

        room_type = candidate["type"]

        if room_type in excluded_types:
            continue

        for _ in range(candidate["count"]):

            counters[room_type] = (
                counters.get(room_type, 0) + 1
            )

            prefix = ROOM_ID_PREFIXES[room_type]

            room_id = (
                f"{prefix}_{counters[room_type]}"
            )

            room = {
                "id": room_id,
                "type": room_type,
            }

            if candidate["dimensions"]:
                room["dimensions"] = dict(
                    candidate["dimensions"]
                )

            if candidate["size"]:
                room["size"] = candidate["size"]

            rooms.append(room)

    return rooms


# =========================================================
# 14. Core requirement extraction
# =========================================================

def extract_core_requirements(prompt):

    text = normalize_prompt(prompt)

    plot = extract_plot(text)

    facing = extract_facing(text)

    house_type = extract_house_type(text)

    excluded_types = extract_excluded_room_types(
        text
    )

    default_unit = (
        plot.get("unit")
        if plot
        else None
    )

    candidates = extract_room_candidates(
        text,
        default_unit=default_unit,
    )

    rooms = build_room_records(
        candidates,
        excluded_types,
    )

    questions = []

    if not plot:
        questions.append(
            "What are the plot width and length?"
        )

    elif not plot.get("unit"):
        questions.append(
            "Are the plot dimensions in feet or meters?"
        )

    if plot and facing:
        plot["facing"] = facing

    if not rooms:
        questions.append(
            "Which rooms should the house contain?"
        )

    return {
        "version": OFFLINE_PARSER_VERSION,
        "normalized_prompt": text,
        "plot": plot,
        "facing": facing,
        "house_type": house_type,
        "excluded_room_types": excluded_types,
        "room_candidates": candidates,
        "rooms": rooms,
        "questions": questions,
        "relationship_extraction_implemented": False,
        "ready_for_generation": False,
    }

# =========================================================
# 15. Room reference resolution
# =========================================================

from copy import deepcopy


def build_room_reference_index(rooms):

    index = {}

    for room in rooms:

        room_type = room["type"]

        index.setdefault(
            room_type, []
        ).append(room["id"])

    return index


def resolve_room_reference(
    alias,
    reference_index,
):

    room_type = ALIAS_LOOKUP.get(alias)

    if not room_type:
        return None

    room_ids = reference_index.get(
        room_type, []
    )

    # Do not guess when multiple rooms
    # have the same type.
    if len(room_ids) != 1:
        return None

    return room_ids[0]


def split_prompt_sentences(text):

    return [
        sentence.strip()
        for sentence in re.split(
            r";|(?<!\d)\.(?!\d)|"
            r"(?<=\d)\.(?=\s|$)",
            text,
        )
        if sentence.strip()
    ]


def build_candidate_room_mapping(core):

    mapping = []

    counters = {}

    rooms_by_id = {
        room["id"]: room
        for room in core["rooms"]
    }

    for candidate in core["room_candidates"]:

        room_type = candidate["type"]

        if room_type in core["excluded_room_types"]:
            continue

        for _ in range(candidate["count"]):

            counters[room_type] = (
                counters.get(room_type, 0) + 1
            )

            room_id = (
                f"{ROOM_ID_PREFIXES[room_type]}_"
                f"{counters[room_type]}"
            )

            if room_id in rooms_by_id:

                mapping.append({
                    "room_id": room_id,
                    "candidate": candidate,
                })

    return mapping

# =========================================================
# 16. Geographic and regional placement
# =========================================================

REGION_ALIASES = {
    "north": "north",
    "northern": "north",
    "south": "south",
    "southern": "south",
    "east": "east",
    "eastern": "east",
    "west": "west",
    "western": "west",
    "northeast": "northeast",
    "northwest": "northwest",
    "southeast": "southeast",
    "southwest": "southwest",
    "front": "front",
    "rear": "rear",
    "back": "rear",
    "left": "left",
    "right": "right",
    "center": "center",
    "centre": "center",
    "central": "center",
    "front left": "front_left",
    "front right": "front_right",
    "rear left": "rear_left",
    "rear right": "rear_right",
}

REGION_PATTERN = "|".join(
    re.escape(region)
    for region in sorted(
        REGION_ALIASES,
        key=len,
        reverse=True,
    )
)


def extract_regional_relationships(core):

    relationships = []
    questions = []

    index = build_room_reference_index(
        core["rooms"]
    )

    sentences = split_prompt_sentences(
        core["normalized_prompt"]
    )

    for sentence in sentences:

        if re.search(
            r"\b(?:main entrance|do not include|"
            r"don't include|must be accessible|"
            r"should be accessible)\b",
            sentence,
        ):
            continue

        matches = list(
            ROOM_PATTERN.finditer(sentence)
        )

        for i, match in enumerate(matches):

            next_start = (
                matches[i + 1].start()
                if i + 1 < len(matches)
                else len(sentence)
            )

            # Only inspect text AFTER this room
            # and BEFORE the next room.
            segment = sentence[
                match.end():next_start
            ]

            region_match = re.search(
                rf"\b(?:in|at|on|towards)\s+"
                rf"(?:the\s+)?"
                rf"({REGION_PATTERN})\b"
                r"(?!\s+of\b)",
                segment,
            )

            if not region_match:
                continue

            room_id = resolve_room_reference(
                match.group(),
                index,
            )

            if room_id is None:

                questions.append(
                    f"Which {match.group()} "
                    "should receive the requested "
                    "location?"
                )

                continue

            location = REGION_ALIASES[
                region_match.group(1)
            ]

            priority = (
                "soft"
                if re.search(
                    r"\b(?:preferably|ideally)\b",
                    segment,
                )
                else "hard"
            )

            relationship = {
                "type": "located_in",
                "source": room_id,
                "location": location,
                "priority": priority,
            }

            if priority == "soft":
                relationship["weight"] = 5

            relationships.append(relationship)

    return relationships, questions

# =========================================================
# 17. Binary spatial relationships
# =========================================================

RELATION_ALIASES = {
    "to the left of": "left_of",
    "left of": "left_of",
    "to the right of": "right_of",
    "right of": "right_of",
    "behind": "behind",
    "in front of": "in_front_of",
    "near": "near",
    "close to": "near",
    "far from": "far_from",
    "away from": "far_from",
    "adjacent to": "adjacent_to",
    "next to": "adjacent_to",
    "beside": "adjacent_to",
    "connected to": "connected",
    "directly connected to": "connected",
}

RELATION_PATTERN = "|".join(
    re.escape(relation)
    for relation in sorted(
        RELATION_ALIASES,
        key=len,
        reverse=True,
    )
)


def extract_binary_relationships(core):

    relationships = []
    questions = []

    index = build_room_reference_index(
        core["rooms"]
    )

    for sentence in split_prompt_sentences(
        core["normalized_prompt"]
    ):

        if re.search(
            r"\b(?:do not include|don't include|"
            r"main entrance|must be accessible|"
            r"should be accessible)\b",
            sentence,
        ):
            continue

        matches = list(
            ROOM_PATTERN.finditer(sentence)
        )

        for first, second in zip(
            matches, matches[1:]
        ):

            between = sentence[
                first.end():second.start()
            ]

            relation_match = re.search(
                rf"\b({RELATION_PATTERN})\s+"
                r"(?:the\s+|a\s+|an\s+)?$",
                between,
            )

            if not relation_match:
                continue

            source = resolve_room_reference(
                first.group(),
                index,
            )

            target = resolve_room_reference(
                second.group(),
                index,
            )

            if (
                source is None
                or target is None
                or source == target
            ):

                questions.append(
                    "Please clarify the relationship "
                    f"between {first.group()} and "
                    f"{second.group()}."
                )

                continue

            relation_type = RELATION_ALIASES[
                relation_match.group(1)
            ]

            priority = (
                "soft"
                if relation_type in {
                    "near", "far_from"
                }
                else "hard"
            )

            if re.search(
                r"\b(?:must|required|mandatory)\b",
                between,
            ):
                priority = "hard"

            if re.search(
                r"\b(?:preferably|ideally)\b",
                between,
            ):
                priority = "soft"

            relationship = {
                "type": relation_type,
                "source": source,
                "target": target,
                "priority": priority,
            }

            if priority == "soft":
                relationship["weight"] = 5

            relationships.append(relationship)

    return relationships, questions

# =========================================================
# 18. Bathroom attachment extraction
# =========================================================

def extract_bathroom_attachments(core):

    rooms = deepcopy(core["rooms"])

    questions = []
    assumptions = []

    index = build_room_reference_index(rooms)

    room_lookup = {
        room["id"]: room
        for room in rooms
    }

    mapping = build_candidate_room_mapping(core)

    master_ids = index.get("MasterRoom", [])
    common_ids = index.get("CommonRoom", [])

    text = core["normalized_prompt"]

    for record in mapping:

        candidate = record["candidate"]

        if candidate["type"] != "Bathroom":
            continue

        if not candidate["attached"]:
            continue

        room_id = record["room_id"]

        alias = candidate["alias"]

        owner = None

        explicit_master = re.search(
            r"\battached (?:master )?bathroom"
            r"[^.;]*?\bfor (?:the )?"
            r"master bedroom\b",
            text,
        )

        explicit_common = re.search(
            r"\battached bathroom"
            r"[^.;]*?\bfor (?:the )?"
            r"common bedroom\b",
            text,
        )

        if (
            explicit_master
            and explicit_common
        ):

            questions.append(
                f"Which bedroom owns {room_id}?"
            )

            continue

        if (
            "master" in alias
            or explicit_master
        ):

            if len(master_ids) == 1:
                owner = master_ids[0]

        elif explicit_common:

            if len(common_ids) == 1:
                owner = common_ids[0]

        elif len(master_ids + common_ids) == 1:

            owner = (
                master_ids + common_ids
            )[0]

        elif len(master_ids) == 1:

            owner = master_ids[0]

            assumptions.append(
                f"{room_id} is assumed to be "
                "attached to the master bedroom."
            )

        if owner is None:

            questions.append(
                f"Which bedroom should "
                f"{room_id} be attached to?"
            )

            continue

        room_lookup[room_id][
            "attached_to"
        ] = owner

    return rooms, questions, assumptions

# =========================================================
# 19. Entrance and privacy requirements
# =========================================================

def extract_architectural_preferences(core):

    text = core["normalized_prompt"]

    entrance = {
        "requested": False,
        "direction": None,
        "opens_into": None,
    }

    for sentence in split_prompt_sentences(text):

        if "main entrance" not in sentence:
            continue

        entrance["requested"] = True

        match = re.search(
            rf"\b({REGION_PATTERN})\b",
            sentence,
        )

        if match:

            entrance["direction"] = (
                REGION_ALIASES[match.group(1)]
            )

        if re.search(
            r"\b(?:open|opens|opening)\s+"
            r"(?:directly\s+)?into\s+"
            r"(?:the\s+)?living room\b",
            sentence,
        ):

            entrance["opens_into"] = (
                "LivingRoom"
            )

    return {
        "main_entrance": entrance,

        "preserve_bedroom_privacy": bool(
            re.search(
                r"\bbedroom privacy\b",
                text,
            )
        ),

        "common_bathroom_public_access": bool(
            re.search(
                r"common bathroom[^.;]*?"
                r"without passing through",
                text,
            )
        ),

        "attached_bathroom_exclusive_access": bool(
            re.search(
                r"attached bathroom[^.;]*?"
                r"exclusively",
                text,
            )
        ),

        "minimize_unused_space": bool(
            re.search(
                r"\bminimize\b[^.;]*?"
                r"\bunused\b",
                text,
            )
        ),
    }

# =========================================================
# 20. Relationship extraction integration
# =========================================================

def deduplicate_relationships(relationships):

    unique = []
    seen = set()

    for relationship in relationships:

        key = (
            relationship.get("type"),
            relationship.get("source"),
            relationship.get("target"),
            relationship.get("location"),
            relationship.get("priority"),
        )

        if key not in seen:

            seen.add(key)
            unique.append(relationship)

    return unique


def extract_spatial_requirements(prompt):

    core = extract_core_requirements(prompt)

    regional, regional_questions = (
        extract_regional_relationships(core)
    )

    binary, binary_questions = (
        extract_binary_relationships(core)
    )

    rooms, attachment_questions, assumptions = (
        extract_bathroom_attachments(core)
    )

    preferences = (
        extract_architectural_preferences(core)
    )

    relationships = deduplicate_relationships(
        regional + binary
    )

    questions = list(dict.fromkeys(
        core["questions"]
        + regional_questions
        + binary_questions
        + attachment_questions
    ))

    specification = {
        "plot": core["plot"],

        "building": {
            "total_floors": 1,
            "floor_level": 0,
        },

        "house_type": (
            core["house_type"] or "Custom"
        ),

        "rooms": rooms,

        "relationships": relationships,
    }

    return {
        "version": OFFLINE_PARSER_VERSION,

        "parser": "offline",

        "core_requirements": core,

        "specification": specification,

        "architectural_preferences": preferences,

        "questions": questions,

        "assumptions": assumptions,

        "relationship_count": len(
            relationships
        ),

        "relationship_extraction_implemented": True,

        # Full validation and unsupported-requirement
        # detection are still pending.
        "ready_for_generation": False,
    }

# =========================================================
# 21. Enhanced room alias support
# =========================================================

PLURAL_ROOM_ALIASES = {
    "master bedrooms": "MasterRoom",
    "common bedrooms": "CommonRoom",
    "guest bedrooms": "CommonRoom",
    "bedrooms": "CommonRoom",
    "living rooms": "LivingRoom",
    "kitchens": "Kitchen",
    "attached bathrooms": "Bathroom",
    "common bathrooms": "Bathroom",
    "bathrooms": "Bathroom",
    "toilets": "Bathroom",
    "dining rooms": "DiningRoom",
    "storage rooms": "Storage",
    "pooja rooms": "PoojaRoom",
    "gardens": "Garden",
    "parking spaces": "Parking",
    "balconies": "Balcony",
}

ALIAS_LOOKUP.update(PLURAL_ROOM_ALIASES)

SORTED_ALIASES = sorted(
    ALIAS_LOOKUP,
    key=len,
    reverse=True,
)

ROOM_PATTERN = re.compile(
    r"\b(?:"
    + "|".join(
        re.escape(alias)
        for alias in SORTED_ALIASES
    )
    + r")\b"
)

# =========================================================
# 22. BHK-based room inference
# =========================================================

def create_default_room(rooms, room_type):

    existing_ids = {
        room["id"] for room in rooms
    }

    prefix = ROOM_ID_PREFIXES[room_type]

    number = 1

    while f"{prefix}_{number}" in existing_ids:
        number += 1

    return {
        "id": f"{prefix}_{number}",
        "type": room_type,
    }


def apply_bhk_room_inference(result):

    result = deepcopy(result)

    spec = result["specification"]

    rooms = spec["rooms"]

    house_type = spec["house_type"]

    excluded = set(
        result["core_requirements"][
            "excluded_room_types"
        ]
    )

    questions = result["questions"]

    assumptions = result["assumptions"]

    match = re.fullmatch(
        r"([123])BHK",
        house_type,
    )

    if not match:
        return result

    expected_bedrooms = int(match.group(1))

    bedroom_types = {
        "MasterRoom",
        "CommonRoom",
    }

    existing_bedrooms = [
        room for room in rooms
        if room["type"] in bedroom_types
    ]

    actual_count = len(existing_bedrooms)

    def add_room(room_type):

        if room_type in excluded:

            questions.append(
                f"{house_type} normally requires "
                f"{room_type}, but you excluded it. "
                "Please clarify."
            )

            return

        room = create_default_room(
            rooms,
            room_type,
        )

        rooms.append(room)

        assumptions.append(
            f"Added {room['id']} as a standard "
            f"{house_type} room."
        )

    # Explicit bedroom counts must not contradict BHK.
    if actual_count > expected_bedrooms:

        questions.append(
            f"You requested {house_type} but "
            f"specified {actual_count} bedrooms. "
            "How many bedrooms do you need?"
        )

    elif 0 < actual_count < expected_bedrooms:

        questions.append(
            f"You requested {house_type} but "
            f"specified only {actual_count} bedrooms. "
            "Should additional bedrooms be included?"
        )

    elif actual_count == 0:

        add_room("MasterRoom")

        for _ in range(expected_bedrooms - 1):
            add_room("CommonRoom")

    for required_type in [
        "LivingRoom",
        "Kitchen",
        "Bathroom",
    ]:

        if not any(
            room["type"] == required_type
            for room in rooms
        ):

            add_room(required_type)

    # Remove the original missing-room question
    # if standard rooms were successfully inferred.
    if rooms:

        result["questions"] = [
            question
            for question in questions
            if question !=
            "Which rooms should the house contain?"
        ]

    return result

# =========================================================
# 23. Unsupported requirement detection
# =========================================================

def remove_exclusion_clauses(text):

    sentences = split_prompt_sentences(text)

    return " ".join(
        sentence
        for sentence in sentences
        if not re.match(
            r"^(?:please\s+)?"
            r"(?:do not include|don't include|"
            r"exclude|no)\b",
            sentence,
        )
    )


def detect_unsupported_requirements(result):

    core = result["core_requirements"]

    text = core["normalized_prompt"]

    positive_text = remove_exclusion_clauses(
        text
    )

    unsupported = []

    # Multiple floors
    floor_patterns = [
        r"\b(?:[2-9]|\d{2,})[\s-]*"
        r"(?:storey|storeys|story|stories|floors)\b",

        r"\b(?:multi-storey|multistorey|"
        r"multi-story|duplex|triplex)\b",

        r"\b(?:first|second|third|upper)"
        r"[\s-]+floor\b",

        r"\bg\s*\+\s*[1-9]\d*\b",
    ]

    if any(
        re.search(pattern, positive_text)
        for pattern in floor_patterns
    ):

        unsupported.append(
            "Multiple floors are not currently supported."
        )

    # BHK scope
    house_type = core["house_type"]

    if house_type:

        number = int(
            house_type.replace("BHK", "")
        )

        if number not in {1, 2, 3}:

            unsupported.append(
                f"{house_type} is outside the current "
                "tested 1BHK to 3BHK scope."
            )

    # Balcony
    if re.search(
        r"\bbalcon(?:y|ies)\b",
        positive_text,
    ):

        unsupported.append(
            "Balconies are not currently supported. "
            "A garden can be requested separately."
        )

    # Architectural spaces not implemented
    unsupported_spaces = {
        "corridor": r"\bcorridors?\b",
        "staircase": r"\bstaircases?\b|\bstairs\b",
        "basement": r"\bbasements?\b",
        "courtyard": r"\bcourtyards?\b",
        "swimming pool": r"\bswimming pools?\b",
        "terrace": r"\bterraces?\b",
    }

    for name, pattern in unsupported_spaces.items():

        if re.search(pattern, positive_text):

            unsupported.append(
                f"{name.capitalize()} support "
                "is not currently implemented."
            )

    return list(dict.fromkeys(unsupported))

# =========================================================
# 24. Additional clarification checks
# =========================================================

def detect_additional_clarifications(result):

    core = result["core_requirements"]

    spec = result["specification"]

    text = core["normalized_prompt"]

    positive_text = remove_exclusion_clauses(
        text
    )

    questions = []

    rooms = spec["rooms"]

    relationships = spec["relationships"]

    # 1. Compass directions require plot facing.
    geographic_regions = {
        "north", "south", "east", "west",
        "northeast", "northwest",
        "southeast", "southwest",
    }

    requires_facing = any(
        relationship.get("location")
        in geographic_regions
        for relationship in relationships
    )

    if requires_facing and not core["facing"]:

        questions.append(
            "Which direction does the plot face: "
            "north, south, east or west?"
        )

    # 2. Contradictory room inclusion/exclusion.
    excluded = set(
        core["excluded_room_types"]
    )

    for candidate in core["room_candidates"]:

        if candidate["type"] in excluded:

            questions.append(
                f"You included and excluded "
                f"{candidate['type']}. "
                "Should this room be included?"
            )

    # 3. Duplicate room declarations.
    # Multiple explicitly counted rooms are allowed,
    # but repeated declarations need clarification.
    candidate_counts = {}

    for candidate in core["room_candidates"]:

        key = candidate["alias"]

        candidate_counts[key] = (
            candidate_counts.get(key, 0) + 1
        )

    for alias, count in candidate_counts.items():

        if count > 1:

            questions.append(
                f"You mentioned '{alias}' "
                f"{count} times. Are these separate "
                "rooms or references to the same room?"
            )

    # 4. Unimplemented advanced relationships.
    advanced_patterns = {
        "between": r"\bbetween\b",

        "ordered sequence": (
            r"\b(?:in this order|"
            r"in the following order|"
            r"left to right|right to left|"
            r"front to rear|rear to front)\b"
        ),

        "explicit proximity distance": (
            rf"\b(?:within|at least|at most)\s+"
            rf"{NUMBER_PATTERN}\s*"
            rf"(?:{UNIT_PATTERN})\s+"
            r"(?:of|from|away)"
        ),

        "room area": (
            r"\b(?:square feet|square meters|"
            r"sq\.?\s*ft|sqft|sq\.?\s*m)\b"
        ),

        "attached garden": (
            r"\b(?:attached garden|"
            r"garden attached to)\b"
        ),
    }

    for name, pattern in advanced_patterns.items():

        if re.search(pattern, positive_text):

            questions.append(
                f"The offline parser cannot yet "
                f"reliably extract {name}. "
                "Please simplify or clarify this requirement."
            )

    # 5. Compound locations.
    compound_location_pattern = (
        rf"\b(?:in|at|on)\s+(?:the\s+)?"
        rf"(?:{REGION_PATTERN})"
        r"(?:\s+region)?\s+"
        r"(?:and|or)\s+(?:the\s+)?"
        rf"(?:{REGION_PATTERN})\b"
    )

    if re.search(
        compound_location_pattern,
        positive_text,
    ):

        questions.append(
            "A room has multiple requested locations. "
            "Please specify its intended region."
        )

    # 6. Ambiguous attachment ownership.
    if any(
        "assumed to be attached" in assumption
        for assumption in result["assumptions"]
    ):

        questions.append(
            "Please specify which bedroom owns "
            "the attached bathroom."
        )

    # 7. Multiple living rooms are outside the
    # current architectural specification.
    living_count = sum(
        room["type"] == "LivingRoom"
        for room in rooms
    )

    if living_count > 1:

        questions.append(
            "Multiple living rooms were detected. "
            "Our current layout requires one living room."
        )

    return list(dict.fromkeys(questions))

# =========================================================
# 25. Standard offline parser response
# =========================================================

from utils.gemini_house_parser_v2 import (
    create_parser_response,
    prepare_validated_architectural_inputs,
    build_user_facing_response,
)


def build_offline_result(
    parser_response,
    prepared_inputs=None,
    preferences=None,
):

    result = {
        "parser_response": parser_response,
        "prepared_inputs": prepared_inputs,
    }

    return {
        "user_response": (
            build_user_facing_response(result)
        ),

        "parser_response": parser_response,

        "prepared_inputs": prepared_inputs,

        "architectural_preferences": (
            preferences or {}
        ),

        "reliability": {
            "parser": "offline",
            "api_calls": 0,
            "external_api_required": False,
        },
    }


# =========================================================
# 26. Main offline parser
# =========================================================

def handle_offline_house_prompt_v2(prompt):

    try:

        # 1. Extract architectural requirements.
        result = extract_spatial_requirements(
            prompt
        )

        # 2. Detect unsupported requests.
        unsupported = (
            detect_unsupported_requirements(
                result
            )
        )

        if unsupported:

            response = create_parser_response(
                status="unsupported",
                unsupported_requirements=unsupported,
            )

            return build_offline_result(response)

        # 3. Infer standard BHK rooms.
        result = apply_bhk_room_inference(
            result
        )

        # 4. Additional clarification.
        questions = list(dict.fromkeys(
            result["questions"]
            + detect_additional_clarifications(
                result
            )
        ))

        assumptions = result["assumptions"]

        preferences = result[
            "architectural_preferences"
        ]

        if questions:

            response = create_parser_response(
                status="clarification_required",
                questions=questions,
                assumptions=assumptions,
            )

            return build_offline_result(
                response,
                preferences=preferences,
            )

        # 5. Construct the raw specification.
        raw_spec = deepcopy(
            result["specification"]
        )

        warnings = [
            "Requirements were extracted using "
            "the local rule-based parser.",

            "Review the extracted specification "
            "before generating the floor plan.",
        ]

        if preferences["main_entrance"]["requested"]:

            warnings.append(
                "Entrance requirements were captured "
                "but their requested direction is not "
                "yet strictly enforced by the solver."
            )

        # 6. Standard parser response.
        response = create_parser_response(
            status="success",
            specification=raw_spec,
            warnings=warnings,
            assumptions=assumptions,
        )

        # 7. Reuse existing architectural validation.
        try:

            prepared_inputs = (
                prepare_validated_architectural_inputs(
                    response
                )
            )

        except ValueError as error:

            response = create_parser_response(
                status="clarification_required",
                questions=[
                    "The architectural specification "
                    f"requires correction: {error}"
                ],
                assumptions=assumptions,
            )

            return build_offline_result(
                response,
                preferences=preferences,
            )

        # 8. Return the common response structure.
        return build_offline_result(
            response,
            prepared_inputs,
            preferences,
        )

    except ValueError as error:

        response = create_parser_response(
            status="clarification_required",
            questions=[str(error)],
        )

        return build_offline_result(response)

    except Exception as error:

        response = create_parser_response(
            status="error",
            error=(
                "Offline parsing failed: "
                f"{type(error).__name__}: {error}"
            ),
        )

        return build_offline_result(response)
