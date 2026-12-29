
import json
import sys

from contextlib import redirect_stdout

from utils.gemini_house_parser_v2 import (
    handle_house_prompt_v2,
)


def main():

    try:

        request = json.loads(
            sys.stdin.read()
        )

        prompt = request["prompt"]

        # Keep diagnostic logs separate from JSON.
        with redirect_stdout(sys.stderr):

            result = handle_house_prompt_v2(
                prompt
            )

        response = {
            "worker_success": True,
            "result": result,
        }

    except Exception as error:

        response = {
            "worker_success": False,
            "error_type": type(error).__name__,
            "error": "Gemini worker execution failed.",
        }

    print(
        json.dumps(
            response,
            ensure_ascii=True,
        )
    )


if __name__ == "__main__":
    main()
