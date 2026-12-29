
import json

from utils.gemini_house_parser_v2 import (
    get_gemini_config,
    create_gemini_client,
    build_gemini_generation_config,
    generate_raw_gemini_json,
    GEMINI_SYSTEM_INSTRUCTION,
)

from utils.gemini_response_schema_v2 import (
    validate_gemini_response_structure,
)


print("\n===== STAGE 3: MILESTONE 4 TESTS =====")


# ============================================================
# TEST 1: ENVIRONMENT CONFIGURATION
# ============================================================

config = get_gemini_config()

assert config["api_key"]

assert config["model"]

print("\nEnvironment configuration loaded.")

print("API key: Available")

print("Model:", config["model"])

print("Timeout:", config["timeout_ms"], "ms")


# ============================================================
# TEST 2: GEMINI CLIENT CREATION
# ============================================================

client = create_gemini_client(config)

assert client is not None

client.close()

print("\nGemini client created successfully.")


# ============================================================
# TEST 3: GENERATION CONFIGURATION
# ============================================================

generation_config = (
    build_gemini_generation_config()
)

assert (
    generation_config.response_mime_type
    == "application/json"
)

assert (
    generation_config.response_json_schema
    is not None
)

assert (
    generation_config.system_instruction
    == GEMINI_SYSTEM_INSTRUCTION
)

print("\nGeneration configuration verified.")

print("System instructions: Available")

print("JSON schema: Available")

print("Response MIME type: application/json")


# ============================================================
# TEST 4: ACTUAL GEMINI API REQUEST
# ============================================================

prompt = """
Generate a 2BHK east-facing house on a
40 x 60 feet plot.

The master bedroom must be exactly
12 x 14 feet.

Provide an attached bathroom for the
master bedroom.

Place the kitchen in the northeast.

Include a dining room near the kitchen.

Provide car parking at the front and
a front garden of at least 120 square feet.
"""

print("\n===== USER PROMPT =====")

print(prompt)

print("\nSending request to Gemini...")

raw_response = generate_raw_gemini_json(
    prompt
)

assert isinstance(raw_response, str)

assert raw_response

print("\nGemini response received!")


# ============================================================
# TEST 5: JSON DECODING
# ============================================================

decoded_response = json.loads(
    raw_response
)

assert isinstance(decoded_response, dict)

print("\nValid JSON response received.")

print("\n===== GEMINI JSON RESPONSE =====")

print(json.dumps(
    decoded_response,
    indent=4,
    ensure_ascii=False,
))


# ============================================================
# TEST 6: PYDANTIC STRUCTURAL VALIDATION
# ============================================================

structured_response = (
    validate_gemini_response_structure(
        decoded_response
    )
)

assert (
    structured_response["status"]
    == "success"
), structured_response

assert (
    structured_response["specification"]
    is not None
)

print("\nGemini response passed Pydantic validation.")


# ============================================================
# FINAL REPORT
# ============================================================

print("\n===== API INTEGRATION SUMMARY =====")

print("Environment configuration: PASS")

print("Gemini client creation: PASS")

print("Generation configuration: PASS")

print("Live API communication: PASS")

print("JSON decoding: PASS")

print("Pydantic response validation: PASS")

print("\nAll Stage 3 Milestone 4 tests passed!")
