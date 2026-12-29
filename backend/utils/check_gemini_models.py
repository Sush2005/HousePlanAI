
from utils.gemini_house_parser_v2 import (
    create_gemini_client,
)

client = create_gemini_client()

try:

    print("\n===== AVAILABLE GEMINI MODELS =====")

    for model in client.models.list():

        print(model.name)

        print(
            "Supported actions:",
            model.supported_actions
        )

        print("-" * 50)

finally:

    client.close()
