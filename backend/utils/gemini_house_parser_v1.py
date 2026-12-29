"""
HousePlan AI
Gemini + Local Architectural Semantic Parser
=============================================

Purpose
-------
Convert a user's natural-language house requirement into the
strict architectural specification expected by HousePlan AI.

Strategy
--------
1. Try Gemini first.
2. Gemini is executed in a separate process.
3. Wait at most GEMINI_TIMEOUT_SECONDS.
4. If Gemini succeeds, validate and use its result.
5. If Gemini fails, hangs, returns invalid JSON, or is unavailable,
   immediately use the deterministic local parser.
6. Both paths return the same output structure.

This module DOES NOT generate geometry, walls, doors, or images.
"""

import json
import multiprocessing as mp
import queue
import re

from utils.architectural_spec_v1 import validate_architectural_spec


# ============================================================
# CONFIGURATION
# ============================================================

GEMINI_TIMEOUT_SECONDS = 8


# ============================================================
# GEMINI SYSTEM INSTRUCTION
# ============================================================

SYSTEM_INSTRUCTION = r"""
You are the semantic requirement parser for a house-plan generation system.

Convert the user's natural-language requirement into ONE strict JSON
architectural specification.

Do NOT design geometry.
Do NOT output coordinates.
Do NOT output individual room dimensions.
Do NOT output bounding boxes.
Do NOT output polygons.
Do NOT output walls.
Do NOT output doors.
Do NOT output tensors.
Do NOT output explanations.

Return JSON only.

The JSON must contain exactly these top-level fields:

{
  "plot": {
    "width": number,
    "length": number,
    "unit": "ft" or "meters"
  },

  "house_type": "1BHK" | "2BHK" | "3BHK" | "4BHK" | "custom",

  "rooms": [
    {
      "id": "room_id",
      "type": "room_type",
      "size": "small" | "medium" | "large"
    }
  ],

  "relationships": [
    {
      "room_a": "room_id",
      "relation": "near" | "access" | "connected",
      "room_b": "room_id"
    }
  ]
}

ALLOWED MODEL ROOM TYPES
------------------------
LivingRoom
MasterRoom
CommonRoom
Kitchen
Bathroom
Balcony
DiningRoom
Storage

ARCHITECTURAL-ONLY ROOM TYPES
-----------------------------
PoojaRoom
Parking

ROOM IDS
--------
LivingRoom:
living_1

MasterRoom:
master_1

CommonRoom:
common_1
common_2
common_3

Master attached bathroom:
attached_bath_1

Common bathroom:
common_bath_1

Kitchen:
kitchen_1

Dining:
dining_1

Balcony:
balcony_1

Storage:
storage_1

Pooja:
pooja_1

Parking:
parking_1

BHK RULES
---------
1BHK:
- one MasterRoom
- zero CommonRoom

2BHK:
- one MasterRoom
- one CommonRoom

3BHK:
- one MasterRoom
- two CommonRoom

4BHK:
- one MasterRoom
- three CommonRoom

DEFAULT SIZES
-------------
LivingRoom = large
MasterRoom = large
CommonRoom = medium
Kitchen = medium
DiningRoom = medium
Bathroom = small
Balcony = small
Storage = small
PoojaRoom = small
Parking = large

ATTACHED BATHROOM
-----------------
If the user requests a master bedroom with an attached bathroom,
create:

{
  "id": "attached_bath_1",
  "type": "Bathroom",
  "size": "small",
  "attached_to": "master_1"
}

Also create:

{
  "room_a": "master_1",
  "relation": "access",
  "room_b": "attached_bath_1"
}

BALCONY
-------
If the user specifies which room should access the balcony,
set attached_to to that room.

Example:

"The balcony should be accessible from one of the common bedrooms."

Use common_1:

{
  "id": "balcony_1",
  "type": "Balcony",
  "size": "small",
  "attached_to": "common_1"
}

Also create:

{
  "room_a": "common_1",
  "relation": "access",
  "room_b": "balcony_1"
}

KITCHEN AND DINING
------------------
If the user requests the kitchen and dining room near each other,
create:

{
  "room_a": "kitchen_1",
  "relation": "near",
  "room_b": "dining_1"
}

NEGATIVE REQUIREMENTS
---------------------
If the user says:

"no balcony"
"without balcony"
"do not include a balcony"
"don't include a balcony"

do not create Balcony.

Return JSON only.
"""


# ============================================================
# BASIC HELPERS
# ============================================================

def _contains_any(text, phrases):
    return any(phrase in text for phrase in phrases)


def _room_exists(rooms, room_id):
    return any(
        room.get("id") == room_id
        for room in rooms
    )


def _add_room_once(rooms, room):
    if not _room_exists(
        rooms,
        room["id"],
    ):
        rooms.append(room)


def _relationship_exists(
    relationships,
    room_a,
    relation,
    room_b,
):
    return any(
        item.get("room_a") == room_a
        and item.get("relation") == relation
        and item.get("room_b") == room_b
        for item in relationships
    )


def _add_relationship_once(
    relationships,
    room_a,
    relation,
    room_b,
):
    if not _relationship_exists(
        relationships,
        room_a,
        relation,
        room_b,
    ):
        relationships.append(
            {
                "room_a": room_a,
                "relation": relation,
                "room_b": room_b,
            }
        )


# ============================================================
# GEMINI PROMPT
# ============================================================

def build_user_prompt(user_request):

    if not isinstance(
        user_request,
        str,
    ):
        raise TypeError(
            "user_request must be a string."
        )

    request = user_request.strip()

    if not request:
        raise ValueError(
            "user_request cannot be empty."
        )

    return (
        SYSTEM_INSTRUCTION
        + "\n\nUSER REQUIREMENT:\n"
        + request
        + "\n\nReturn the architectural JSON object only."
    )


# ============================================================
# JSON CLEANER
# ============================================================

def _clean_json_text(text):

    if text is None:
        raise ValueError(
            "Gemini returned an empty response."
        )

    cleaned = str(text).strip()

    if not cleaned:
        raise ValueError(
            "Gemini returned an empty response."
        )

    # Remove Markdown fences.

    if cleaned.startswith("```"):

        cleaned = re.sub(
            r"^```(?:json)?\s*",
            "",
            cleaned,
            flags=re.I,
        )

        cleaned = re.sub(
            r"\s*```$",
            "",
            cleaned,
        )

    # Extract first JSON object.

    first = cleaned.find("{")
    last = cleaned.rfind("}")

    if (
        first >= 0
        and last > first
    ):
        cleaned = cleaned[
            first:last + 1
        ]

    return cleaned.strip()


# ============================================================
# GEMINI RESPONSE VALIDATION
# ============================================================

def parse_response_text(response_text):

    cleaned = _clean_json_text(
        response_text
    )

    try:

        spec = json.loads(
            cleaned
        )

    except json.JSONDecodeError as exc:

        raise ValueError(
            "Gemini response is not valid JSON. "
            f"JSON error: {exc}"
        ) from exc

    validation = (
        validate_architectural_spec(
            spec
        )
    )

    if not validation["valid"]:

        errors = validation.get(
            "errors",
            [],
        )

        raise ValueError(
            "Gemini produced an invalid "
            "architectural specification:\n"
            + "\n".join(
                f"- {error}"
                for error in errors
            )
        )

    return {
        "house_spec": spec,
        "validation": validation,
    }


# ============================================================
# LOCAL PARSER - PLOT
# ============================================================

def _extract_plot(user_request):

    text = user_request.lower()

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)",
        text,
        flags=re.I,
    )

    if not match:

        raise ValueError(
            "Could not determine plot dimensions. "
            "Use a format such as '30 x 40 ft'."
        )

    width = float(
        match.group(1)
    )

    length = float(
        match.group(2)
    )

    if width.is_integer():
        width = int(width)

    if length.is_integer():
        length = int(length)

    if _contains_any(
        text,
        (
            "meter",
            "meters",
            "metre",
            "metres",
        ),
    ):
        unit = "meters"

    else:
        unit = "ft"

    return {
        "width": width,
        "length": length,
        "unit": unit,
    }


# ============================================================
# LOCAL PARSER - BHK
# ============================================================

def _extract_bhk(user_request):

    text = user_request.lower()

    match = re.search(
        r"\b([1-4])\s*bhk\b",
        text,
        flags=re.I,
    )

    if not match:

        return (
            None,
            "custom",
        )

    count = int(
        match.group(1)
    )

    return (
        count,
        f"{count}BHK",
    )


# ============================================================
# BALCONY EXCLUSION
# ============================================================

def _balcony_is_excluded(text):

    patterns = (
        r"do\s+not\s+include\s+(?:a\s+|the\s+)?balcony",
        r"don't\s+include\s+(?:a\s+|the\s+)?balcony",
        r"without\s+(?:a\s+|the\s+)?balcony",
        r"\bno\s+balcony\b",
        r"exclude\s+(?:a\s+|the\s+)?balcony",
        r"remove\s+(?:a\s+|the\s+)?balcony",
    )

    return any(
        re.search(
            pattern,
            text,
            flags=re.I,
        )
        for pattern in patterns
    )


# ============================================================
# ATTACHED MASTER BATH
# ============================================================

def _master_attached_bath_requested(text):

    patterns = (
        r"master\s+bedroom\s+with\s+(?:an?\s+)?attached\s+bathroom",
        r"master\s+bedroom\s+with\s+(?:an?\s+)?attached\s+bath",
        r"master\s+room\s+with\s+(?:an?\s+)?attached\s+bathroom",
        r"master\s+room\s+with\s+(?:an?\s+)?attached\s+bath",
        r"attached\s+bathroom\s+(?:for|to)\s+(?:the\s+)?master",
        r"attached\s+bath\s+(?:for|to)\s+(?:the\s+)?master",
        r"master\s+bedroom\s+with\s+(?:an?\s+)?ensuite",
        r"master\s+room\s+with\s+(?:an?\s+)?ensuite",
    )

    return any(
        re.search(
            pattern,
            text,
            flags=re.I,
        )
        for pattern in patterns
    )


# ============================================================
# COMMON BATH
# ============================================================

def _common_bath_requested(text):

    return _contains_any(
        text,
        (
            "common bathroom",
            "common bath",
            "shared bathroom",
            "shared bath",
            "separate bathroom",
            "separate bath",
        ),
    )


# ============================================================
# BALCONY TARGET
# ============================================================

def _detect_balcony_target(
    text,
    rooms,
):

    # --------------------------------------------------------
    # MASTER BEDROOM
    # --------------------------------------------------------

    master_patterns = (
        r"balcony.*accessible\s+from.*master\s+bedroom",
        r"balcony.*accessible\s+from.*master\s+room",
        r"balcony.*attached\s+to.*master\s+bedroom",
        r"balcony.*attached\s+to.*master\s+room",
        r"balcony.*connected\s+to.*master\s+bedroom",
        r"balcony.*connected\s+to.*master\s+room",
        r"master\s+bedroom.*access.*balcony",
        r"master\s+room.*access.*balcony",
    )

    for pattern in master_patterns:

        if re.search(
            pattern,
            text,
            flags=re.I,
        ):

            if _room_exists(
                rooms,
                "master_1",
            ):
                return "master_1"

    # --------------------------------------------------------
    # NUMBERED COMMON ROOM
    # --------------------------------------------------------

    numbered = re.search(
        r"balcony.*(?:common\s+bedroom|common\s+room)\s*([1-9])",
        text,
        flags=re.I,
    )

    if numbered:

        room_id = (
            f"common_{int(numbered.group(1))}"
        )

        if _room_exists(
            rooms,
            room_id,
        ):
            return room_id

    # --------------------------------------------------------
    # GENERIC COMMON BEDROOM
    # --------------------------------------------------------

    common_patterns = (
        r"balcony.*accessible\s+from.*common\s+bedroom",
        r"balcony.*accessible\s+from.*common\s+room",
        r"balcony.*accessible\s+from.*one\s+of\s+the\s+common",
        r"balcony.*attached\s+to.*common\s+bedroom",
        r"balcony.*attached\s+to.*common\s+room",
        r"balcony.*connected\s+to.*common\s+bedroom",
        r"balcony.*connected\s+to.*common\s+room",
        r"common\s+bedroom.*access.*balcony",
        r"common\s+room.*access.*balcony",
    )

    for pattern in common_patterns:

        if re.search(
            pattern,
            text,
            flags=re.I,
        ):

            if _room_exists(
                rooms,
                "common_1",
            ):
                return "common_1"

    # --------------------------------------------------------
    # LIVING ROOM
    # --------------------------------------------------------

    living_patterns = (
        r"balcony.*accessible\s+from.*living\s+room",
        r"balcony.*attached\s+to.*living\s+room",
        r"balcony.*connected\s+to.*living\s+room",
        r"living\s+room.*access.*balcony",
    )

    for pattern in living_patterns:

        if re.search(
            pattern,
            text,
            flags=re.I,
        ):
            return "living_1"

    return None


# ============================================================
# LOCAL HOUSE PARSER
# ============================================================

def local_house_parser(user_request):

    if not isinstance(
        user_request,
        str,
    ):
        raise TypeError(
            "user_request must be a string."
        )

    request = user_request.strip()

    if not request:

        raise ValueError(
            "user_request cannot be empty."
        )

    text = request.lower()

    print()
    print("=" * 80)
    print(
        "LOCAL HOUSEPLAN SEMANTIC PARSER"
    )
    print("=" * 80)

    print(
        "Parsing the requirement locally..."
    )

    # ========================================================
    # PLOT
    # ========================================================

    plot = _extract_plot(
        request
    )

    # ========================================================
    # BHK
    # ========================================================

    bhk_count, house_type = (
        _extract_bhk(
            request
        )
    )

    rooms = []
    relationships = []

    # ========================================================
    # LIVING
    # ========================================================

    _add_room_once(
        rooms,
        {
            "id": "living_1",
            "type": "LivingRoom",
            "size": "large",
        },
    )

    # ========================================================
    # BEDROOMS
    # ========================================================

    if bhk_count is not None:

        # Master bedroom.

        _add_room_once(
            rooms,
            {
                "id": "master_1",
                "type": "MasterRoom",
                "size": "large",
            },
        )

        # Remaining bedrooms.

        common_count = max(
            bhk_count - 1,
            0,
        )

        for index in range(
            1,
            common_count + 1,
        ):

            _add_room_once(
                rooms,
                {
                    "id": f"common_{index}",
                    "type": "CommonRoom",
                    "size": "medium",
                },
            )

    else:

        # Custom house request.

        if _contains_any(
            text,
            (
                "master bedroom",
                "master room",
            ),
        ):

            _add_room_once(
                rooms,
                {
                    "id": "master_1",
                    "type": "MasterRoom",
                    "size": "large",
                },
            )

    # ========================================================
    # MASTER ATTACHED BATHROOM
    # ========================================================

    master_attached_bath = (
        _master_attached_bath_requested(
            text
        )
    )

    if (
        master_attached_bath
        and _room_exists(
            rooms,
            "master_1",
        )
    ):

        _add_room_once(
            rooms,
            {
                "id": "attached_bath_1",
                "type": "Bathroom",
                "size": "small",
                "attached_to": "master_1",
            },
        )

        _add_relationship_once(
            relationships,
            "master_1",
            "access",
            "attached_bath_1",
        )

    # ========================================================
    # COMMON BATHROOM
    # ========================================================

    if _common_bath_requested(
        text
    ):

        _add_room_once(
            rooms,
            {
                "id": "common_bath_1",
                "type": "Bathroom",
                "size": "small",
            },
        )

    elif (
        not master_attached_bath
        and re.search(
            r"\b(?:one|1)\s+bathroom\b",
            text,
            flags=re.I,
        )
    ):

        _add_room_once(
            rooms,
            {
                "id": "common_bath_1",
                "type": "Bathroom",
                "size": "small",
            },
        )

    # ========================================================
    # KITCHEN
    # ========================================================

    kitchen_requested = (
        "kitchen" in text
    )

    if kitchen_requested:

        _add_room_once(
            rooms,
            {
                "id": "kitchen_1",
                "type": "Kitchen",
                "size": "medium",
            },
        )

    # ========================================================
    # DINING
    # ========================================================

    dining_requested = (
        _contains_any(
            text,
            (
                "dining room",
                "dining area",
                "dining space",
                "dining",
            ),
        )
    )

    if dining_requested:

        _add_room_once(
            rooms,
            {
                "id": "dining_1",
                "type": "DiningRoom",
                "size": "medium",
            },
        )

    # ========================================================
    # KITCHEN NEAR DINING
    # ========================================================

    if (
        kitchen_requested
        and dining_requested
    ):

        near_patterns = (
            r"kitchen.*near.*dining",
            r"dining.*near.*kitchen",
            r"kitchen.*close\s+to.*dining",
            r"dining.*close\s+to.*kitchen",
            r"kitchen.*next\s+to.*dining",
            r"dining.*next\s+to.*kitchen",
        )

        if any(
            re.search(
                pattern,
                text,
                flags=re.I,
            )
            for pattern in near_patterns
        ):

            _add_relationship_once(
                relationships,
                "kitchen_1",
                "near",
                "dining_1",
            )

    # ========================================================
    # POOJA
    # ========================================================

    if _contains_any(
        text,
        (
            "pooja room",
            "puja room",
            "prayer room",
            "pooja",
            "puja",
        ),
    ):

        _add_room_once(
            rooms,
            {
                "id": "pooja_1",
                "type": "PoojaRoom",
                "size": "small",
            },
        )

    # ========================================================
    # PARKING
    # ========================================================

    if _contains_any(
        text,
        (
            "car parking",
            "parking area",
            "parking space",
            "parking",
            "car porch",
        ),
    ):

        _add_room_once(
            rooms,
            {
                "id": "parking_1",
                "type": "Parking",
                "size": "large",
            },
        )

    # ========================================================
    # STORAGE
    # ========================================================

    if _contains_any(
        text,
        (
            "storage room",
            "store room",
            "storeroom",
            "storage",
        ),
    ):

        _add_room_once(
            rooms,
            {
                "id": "storage_1",
                "type": "Storage",
                "size": "small",
            },
        )

    # ========================================================
    # BALCONY
    # ========================================================

    balcony_requested = (
        "balcony" in text
        and not _balcony_is_excluded(
            text
        )
    )

    if balcony_requested:

        balcony_target = (
            _detect_balcony_target(
                text,
                rooms,
            )
        )

        balcony_room = {
            "id": "balcony_1",
            "type": "Balcony",
            "size": "small",
        }

        if balcony_target:

            balcony_room[
                "attached_to"
            ] = balcony_target

        _add_room_once(
            rooms,
            balcony_room,
        )

        if balcony_target:

            connected_requested = bool(
                re.search(
                    r"balcony.*connected\s+to",
                    text,
                    flags=re.I,
                )
            )

            relation = (
                "connected"
                if connected_requested
                else "access"
            )

            _add_relationship_once(
                relationships,
                balcony_target,
                relation,
                "balcony_1",
            )

    # ========================================================
    # FINAL SPECIFICATION
    # ========================================================

    spec = {
        "plot": plot,
        "house_type": house_type,
        "rooms": rooms,
        "relationships": relationships,
    }

    # ========================================================
    # VALIDATION
    # ========================================================

    validation = (
        validate_architectural_spec(
            spec
        )
    )

    print()
    print(
        "Local parser specification:"
    )

    print(
        json.dumps(
            spec,
            indent=2,
        )
    )

    print()
    print(
        "Local architectural validation:"
    )

    print(
        json.dumps(
            validation,
            indent=2,
        )
    )

    if not validation["valid"]:

        errors = validation.get(
            "errors",
            [],
        )

        raise ValueError(
            "Local parser produced an invalid "
            "architectural specification:\n"
            + "\n".join(
                f"- {error}"
                for error in errors
            )
        )

    print()
    print(
        "LOCAL ARCHITECTURAL PARSING: PASS"
    )

    print("=" * 80)

    return {
        "house_spec": spec,
        "validation": validation,
    }


# ============================================================
# LOCAL FALLBACK WRAPPER
# ============================================================

def _run_local_fallback(
    user_request,
    reason,
):

    print()
    print("-" * 80)

    print(
        "SWITCHING TO LOCAL HOUSEPLAN PARSER"
    )

    print(
        f"Reason: {reason}"
    )

    print("-" * 80)

    result = local_house_parser(
        user_request
    )

    print()
    print(
        "LOCAL FALLBACK PARSING: PASS"
    )

    print(
        "Continuing with the existing "
        "HousePlan pipeline..."
    )

    print("=" * 80)

    return {
        "user_request": user_request,
        "model_name": "local-houseplan-parser",
        "house_spec": result["house_spec"],
        "validation": result["validation"],
        "interaction_id": None,
    }


# ============================================================
# GEMINI WORKER
# ============================================================

def _gemini_worker(
    api_key,
    model_name,
    prompt,
    result_queue,
):
    """
    Execute Gemini in a separate Windows process.

    This allows the parent HousePlan process to stop waiting
    if Gemini hangs.
    """

    try:

        from google import genai

        client = genai.Client(
            api_key=api_key
        )

        interaction = (
            client.interactions.create(
                model=model_name,
                input=prompt,
            )
        )

        response_text = getattr(
            interaction,
            "output_text",
            None,
        )

        interaction_id = getattr(
            interaction,
            "id",
            None,
        )

        if not response_text:

            raise ValueError(
                "Gemini returned no output_text."
            )

        result_queue.put(
            (
                "success",
                response_text,
                interaction_id,
            )
        )

    except Exception as exc:

        try:

            result_queue.put(
                (
                    "error",
                    str(exc),
                    None,
                )
            )

        except Exception:
            pass


# ============================================================
# MAIN PUBLIC PARSER
# ============================================================

def parse_house_request_with_gemini(
    user_request,
    api_key=None,
    model_name="gemini-3.8-flash",
):
    """
    Public function used by test_plot_v21.py.

    Gemini is preferred.

    If Gemini:
    - is unavailable
    - returns 503
    - raises another API error
    - hangs for more than 8 seconds
    - returns empty output
    - returns invalid JSON
    - returns an invalid architectural specification

    the local parser is used automatically.
    """

    # ========================================================
    # INPUT VALIDATION
    # ========================================================

    if not isinstance(
        user_request,
        str,
    ):

        raise TypeError(
            "user_request must be a string."
        )

    user_request = (
        user_request.strip()
    )

    if not user_request:

        raise ValueError(
            "user_request cannot be empty."
        )

    print()
    print("=" * 80)
    print(
        "HOUSEPLAN SEMANTIC PARSER"
    )
    print("=" * 80)

    # ========================================================
    # API KEY CHECK
    # ========================================================

    if not api_key:

        return _run_local_fallback(
            user_request,
            "Gemini API key is not available.",
        )

    # ========================================================
    # SDK CHECK
    # ========================================================

    try:

        from google import genai

        # Reference variable so static tools do not regard
        # the import as unused.
        _ = genai

    except Exception as exc:

        return _run_local_fallback(
            user_request,
            (
                "Google GenAI SDK is unavailable: "
                f"{exc}"
            ),
        )

    # ========================================================
    # BUILD PROMPT
    # ========================================================

    try:

        prompt = build_user_prompt(
            user_request
        )

    except Exception as exc:

        return _run_local_fallback(
            user_request,
            (
                "Gemini prompt could not be built: "
                f"{exc}"
            ),
        )

    # ========================================================
    # START GEMINI
    # ========================================================

    print()
    print(
        f"Trying Gemini: {model_name}"
    )

    print(
        f"Gemini time limit: "
        f"{GEMINI_TIMEOUT_SECONDS} seconds"
    )

    process = None
    result_queue = None

    try:

        # "spawn" is the correct multiprocessing style
        # for Windows.

        context = mp.get_context(
            "spawn"
        )

        result_queue = (
            context.Queue()
        )

        process = context.Process(
            target=_gemini_worker,
            args=(
                api_key,
                model_name,
                prompt,
                result_queue,
            ),
        )

        process.daemon = True

        process.start()

        # ====================================================
        # WAIT ONLY FOR THE DEFINED TIME
        # ====================================================

        process.join(
            GEMINI_TIMEOUT_SECONDS
        )

        # ====================================================
        # TIMEOUT
        # ====================================================

        if process.is_alive():

            print()
            print(
                "GEMINI TIMEOUT"
            )

            print(
                f"Gemini did not respond within "
                f"{GEMINI_TIMEOUT_SECONDS} seconds."
            )

            print(
                "Stopping Gemini request..."
            )

            process.terminate()

            process.join(
                timeout=2
            )

            if process.is_alive():

                try:

                    process.kill()

                    process.join(
                        timeout=1
                    )

                except Exception:
                    pass

            return _run_local_fallback(
                user_request,
                (
                    f"Gemini exceeded the "
                    f"{GEMINI_TIMEOUT_SECONDS}-second "
                    "time limit."
                ),
            )

        # ====================================================
        # WORKER FINISHED
        # ====================================================

        try:

            status, value, interaction_id = (
                result_queue.get(
                    timeout=1
                )
            )

        except queue.Empty:

            return _run_local_fallback(
                user_request,
                (
                    "Gemini process finished but "
                    "returned no result."
                ),
            )

        # ====================================================
        # GEMINI ERROR
        # ====================================================

        if status != "success":

            error_message = str(
                value
            )

            if len(error_message) > 700:

                error_message = (
                    error_message[:700]
                    + "..."
                )

            print()
            print(
                "Gemini request failed."
            )

            print()
            print(
                "Gemini error:"
            )

            print(
                error_message
            )

            return _run_local_fallback(
                user_request,
                "Gemini API request failed.",
            )

        # ====================================================
        # GEMINI RESPONSE
        # ====================================================

        response_text = value

        print()
        print(
            "Gemini responded successfully."
        )

        # ====================================================
        # VALIDATE GEMINI OUTPUT
        # ====================================================

        try:

            parsed = parse_response_text(
                response_text
            )

        except Exception as exc:

            print()
            print(
                "Gemini response was received, "
                "but it was not usable."
            )

            print(
                f"Reason: {exc}"
            )

            return _run_local_fallback(
                user_request,
                (
                    "Gemini returned an invalid "
                    "architectural specification."
                ),
            )

        # ====================================================
        # SUCCESS
        # ====================================================

        print()
        print(
            "GEMINI ARCHITECTURAL PARSING: PASS"
        )

        print(
            f"Parser used: {model_name}"
        )

        print("=" * 80)

        return {
            "user_request": user_request,
            "model_name": model_name,
            "house_spec": parsed["house_spec"],
            "validation": parsed["validation"],
            "interaction_id": interaction_id,
        }

    # ========================================================
    # MULTIPROCESSING ERROR
    # ========================================================

    except Exception as exc:

        print()
        print(
            "Gemini execution could not be completed."
        )

        print(
            f"Reason: {exc}"
        )

        return _run_local_fallback(
            user_request,
            (
                "Gemini execution process failed."
            ),
        )

    # ========================================================
    # CLEANUP
    # ========================================================

    finally:

        if process is not None:

            try:

                if process.is_alive():

                    process.terminate()

                    process.join(
                        timeout=1
                    )

            except Exception:
                pass

            try:
                process.close()
            except Exception:
                pass

        if result_queue is not None:

            try:
                result_queue.close()
            except Exception:
                pass

            try:
                result_queue.join_thread()
            except Exception:
                pass