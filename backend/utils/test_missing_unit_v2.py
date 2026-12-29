import json

from utils.gemini_house_parser_v2 import (
    handle_house_prompt_v2,
)

prompt = "Generate a 2BHK house on a 40 x 60 plot."

print("\n===== MISSING UNIT TEST =====")

print("Prompt:", prompt)

result = handle_house_prompt_v2(prompt)

response = result["user_response"]

print(json.dumps(response, indent=4))

assert response["status"] == "clarification_required"

assert response["can_generate_plan"] is False

assert result["prepared_inputs"] is None

assert len(response["questions"]) > 0

print("\nMissing measurement unit test - PASS")