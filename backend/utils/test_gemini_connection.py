
from google import genai
from google.genai import types

from utils.gemini_house_parser_v2 import (
    get_gemini_config,
)

config = get_gemini_config()

client = genai.Client(
    api_key=config["api_key"]
)

models_to_test = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
]

print("\n===== GEMINI CONNECTION TEST =====")

try:

    for model in models_to_test:

        print(f"\nTesting: {model}")

        try:

            response = client.models.generate_content(
                model=model,
                contents="Reply with the word SUCCESS.",
                config=types.GenerateContentConfig(
                    automatic_function_calling=(
                        types.AutomaticFunctionCallingConfig(
                            disable=True
                        )
                    )
                ),
            )

            if response.text:
                print("Status: PASS")
                print("Response:", response.text)
            else:
                print("Status: Empty response")

        except Exception as e:

            print("Status: FAILED")
            print("Error:", str(e))

        print("-" * 50)

finally:

    client.close()
