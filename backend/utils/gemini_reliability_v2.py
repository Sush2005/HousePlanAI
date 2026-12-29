
import os
import time
import socket
import httpx
from google.genai.errors import APIError


# ============================================================
# 1. DEFAULT FALLBACK MODELS
# ============================================================

DEFAULT_FALLBACK_MODELS = [

    "gemini-3.5-flash",

    "gemini-3.1-flash-lite",

]


# ============================================================
# 2. RETRY CONFIGURATION
# ============================================================

MAX_ATTEMPTS_PER_MODEL = 2

MAX_TOTAL_ATTEMPTS = 4

INITIAL_RETRY_DELAY_SECONDS = 2

RETRY_BACKOFF_MULTIPLIER = 2

MAX_RETRY_DELAY_SECONDS = 15


# ============================================================
# 3. RETRYABLE API ERRORS
# ============================================================

RETRYABLE_API_ERROR_CODES = {

    408,  # Request timeout

    429,  # Rate limit

    500,  # Internal server error

    502,  # Bad gateway

    503,  # Service unavailable

    504,  # Deadline exceeded

}


# ============================================================
# 4. MODEL AVAILABILITY ERRORS
# ============================================================

MODEL_FALLBACK_ERROR_CODES = {

    404,  # Model unavailable

}


# ============================================================
# 5. NON-RETRYABLE API ERRORS
# ============================================================

NON_RETRYABLE_API_ERROR_CODES = {

    400,  # Invalid request

    401,  # Authentication failure

    403,  # Permission denied

}


# ============================================================
# 6. BUILD MODEL FALLBACK ORDER
# ============================================================

def build_model_fallback_order(primary_model):

    if not isinstance(primary_model, str):

        raise ValueError(
            "Primary model must be a string."
        )

    primary_model = primary_model.strip()

    if not primary_model:

        raise ValueError(
            "Primary model cannot be empty."
        )

    configured_fallbacks = os.getenv(
        "GEMINI_FALLBACK_MODELS"
    )

    if configured_fallbacks is None:

        fallback_models = DEFAULT_FALLBACK_MODELS

    else:

        fallback_models = [

            model.strip()

            for model in configured_fallbacks.split(",")

            if model.strip()

        ]

    model_order = []

    for model in [primary_model] + fallback_models:

        if model not in model_order:

            model_order.append(model)

    return model_order


# ============================================================
# 7. CALCULATE RETRY DELAY
# ============================================================

def calculate_retry_delay(retry_index):

    if (
        isinstance(retry_index, bool)
        or not isinstance(retry_index, int)
        or retry_index < 0
    ):

        raise ValueError(
            "Retry index must be a non-negative integer."
        )

    delay = INITIAL_RETRY_DELAY_SECONDS

    for _ in range(retry_index):

        delay *= RETRY_BACKOFF_MULTIPLIER

        if delay >= MAX_RETRY_DELAY_SECONDS:

            return MAX_RETRY_DELAY_SECONDS

    return min(
        delay,
        MAX_RETRY_DELAY_SECONDS
    )

# ============================================================
# 8. ERROR CLASSIFICATION CONSTANTS
# ============================================================

ERROR_ACTION_RETRY = "retry"

ERROR_ACTION_FALLBACK = "fallback"

ERROR_ACTION_STOP = "stop"


NETWORK_ERROR_TYPES = (

    httpx.TransportError,

    ConnectionError,

    TimeoutError,

    socket.gaierror,

)


API_ERROR_MESSAGES = {

    400: "Invalid API request.",

    401: "API authentication failed.",

    403: "API permission denied.",

    404: "Requested Gemini model is unavailable.",

    408: "API request timed out.",

    429: "API rate limit or quota exceeded.",

    500: "Internal API server error.",

    502: "API gateway error.",

    503: "Gemini service is temporarily unavailable.",

    504: "Gemini request deadline exceeded.",

}

# ============================================================
# 9. STANDARDIZED ERROR CLASSIFICATION
# ============================================================

def create_error_classification(
    action,
    category,
    message,
    error_code=None
):

    if action not in {
        ERROR_ACTION_RETRY,
        ERROR_ACTION_FALLBACK,
        ERROR_ACTION_STOP,
    }:

        raise ValueError(
            "Invalid error action."
        )

    return {

        "action": action,

        "category": category,

        "error_code": error_code,

        "message": message,

        "retryable": (
            action == ERROR_ACTION_RETRY
        ),

        "fallback_allowed": (
            action in {
                ERROR_ACTION_RETRY,
                ERROR_ACTION_FALLBACK,
            }
        ),

    }

# ============================================================
# 10. CLASSIFY GEMINI ERRORS
# ============================================================

def classify_gemini_error(error):

    # --------------------------------------------------------
    # GEMINI API ERRORS
    # --------------------------------------------------------

    if isinstance(error, APIError):

        error_code = error.code

        message = API_ERROR_MESSAGES.get(
            error_code,
            "Unexpected Gemini API error."
        )

        if error_code in RETRYABLE_API_ERROR_CODES:

            return create_error_classification(

                action=ERROR_ACTION_RETRY,

                category=(
                    "rate_limit"
                    if error_code == 429
                    else "temporary_api_error"
                ),

                message=message,

                error_code=error_code,

            )

        if error_code in MODEL_FALLBACK_ERROR_CODES:

            return create_error_classification(

                action=ERROR_ACTION_FALLBACK,

                category="model_unavailable",

                message=message,

                error_code=error_code,

            )

        if error_code in NON_RETRYABLE_API_ERROR_CODES:

            return create_error_classification(

                action=ERROR_ACTION_STOP,

                category=(
                    "authentication_error"
                    if error_code in {401, 403}
                    else "invalid_request"
                ),

                message=message,

                error_code=error_code,

            )

        return create_error_classification(

            action=ERROR_ACTION_STOP,

            category="unknown_api_error",

            message=message,

            error_code=error_code,

        )


    # --------------------------------------------------------
    # NETWORK ERRORS
    # --------------------------------------------------------

    if isinstance(error, NETWORK_ERROR_TYPES):

        return create_error_classification(

            action=ERROR_ACTION_RETRY,

            category="network_error",

            message=(
                "Unable to communicate with "
                "the Gemini service."
            ),

        )


    # --------------------------------------------------------
    # UNKNOWN ERRORS
    # --------------------------------------------------------

    return create_error_classification(

        action=ERROR_ACTION_STOP,

        category="unexpected_error",

        message=(
            "An unexpected processing error occurred."
        ),

    )

# ============================================================
# 11. STANDARDIZED ATTEMPT RESULT
# ============================================================

def create_attempt_result(
    success,
    model,
    attempts,
    response=None,
    error=None,
    attempt_history=None,
):

    return {

        "success": success,

        "model": model,

        "attempts": attempts,

        "response": response,

        "error": error,

        "attempt_history": (
            attempt_history
            if attempt_history is not None
            else []
        ),

    }


# ============================================================
# 12. EXECUTE REQUEST WITH RETRY
# ============================================================

def execute_request_with_retry(
    request_function,
    model,
    max_attempts=MAX_ATTEMPTS_PER_MODEL,
    sleep_function=time.sleep,
):

    if not callable(request_function):

        raise ValueError(
            "Request function must be callable."
        )

    if (
        not isinstance(model, str)
        or not model.strip()
    ):

        raise ValueError(
            "Model name cannot be empty."
        )

    if (
        isinstance(max_attempts, bool)
        or not isinstance(max_attempts, int)
        or max_attempts < 1
        or max_attempts > MAX_ATTEMPTS_PER_MODEL
    ):

        raise ValueError(
            "Invalid maximum attempt count."
        )

    attempt_history = []

    for attempt in range(1, max_attempts + 1):

        try:

            response = request_function(model)

            attempt_history.append({

                "model": model,

                "attempt": attempt,

                "status": "success",

            })

            return create_attempt_result(

                success=True,

                model=model,

                attempts=attempt,

                response=response,

                attempt_history=attempt_history,

            )

        except Exception as error:

            classification = classify_gemini_error(
                error
            )

            attempt_history.append({

                "model": model,

                "attempt": attempt,

                "status": "failed",

                "error": classification,

            })

            should_retry = (

                classification["retryable"]

                and attempt < max_attempts

            )

            if not should_retry:

                return create_attempt_result(

                    success=False,

                    model=model,

                    attempts=attempt,

                    error=classification,

                    attempt_history=attempt_history,

                )

            retry_delay = calculate_retry_delay(
                attempt - 1
            )

            attempt_history[-1][
                "retry_delay_seconds"
            ] = retry_delay

            sleep_function(retry_delay)

# ============================================================
# 13. STANDARDIZED FALLBACK RESULT
# ============================================================

def create_fallback_result(
    success,
    primary_model,
    selected_model=None,
    response=None,
    error=None,
    total_attempts=0,
    attempted_models=None,
    attempt_history=None,
    termination_reason=None,
):

    return {
        "success": success,

        "primary_model": primary_model,

        "selected_model": selected_model,

        "fallback_used": (
            success
            and selected_model != primary_model
        ),

        "response": response,

        "error": error,

        "total_attempts": total_attempts,

        "attempted_models": (
            attempted_models
            if attempted_models is not None
            else []
        ),

        "attempt_history": (
            attempt_history
            if attempt_history is not None
            else []
        ),

        "termination_reason": termination_reason,
    }


# ============================================================
# 14. EXECUTE REQUEST WITH MODEL FALLBACK
# ============================================================

def execute_request_with_fallback(
    request_function,
    primary_model,
    max_total_attempts=MAX_TOTAL_ATTEMPTS,
    sleep_function=time.sleep,
):

    # Validate inputs

    if not callable(request_function):

        raise ValueError(
            "Request function must be callable."
        )

    if not callable(sleep_function):

        raise ValueError(
            "Sleep function must be callable."
        )

    if (
        isinstance(max_total_attempts, bool)
        or not isinstance(max_total_attempts, int)
        or max_total_attempts < 1
        or max_total_attempts > MAX_TOTAL_ATTEMPTS
    ):

        raise ValueError(
            "Invalid total attempt budget."
        )

    # Build configured model order

    model_order = build_model_fallback_order(
        primary_model
    )

    primary_model = model_order[0]

    total_attempts = 0

    attempted_models = []

    attempt_history = []

    last_error = None


    # Iterate through available models

    for model in model_order:

        remaining_attempts = (
            max_total_attempts - total_attempts
        )

        if remaining_attempts <= 0:

            break


        # Calculate attempts allowed for this model

        allowed_attempts = min(

            MAX_ATTEMPTS_PER_MODEL,

            remaining_attempts,

        )

        attempted_models.append(model)


        # Execute request using existing retry utility

        result = execute_request_with_retry(

            request_function=request_function,

            model=model,

            max_attempts=allowed_attempts,

            sleep_function=sleep_function,

        )


        # Update global attempt count

        total_attempts += result["attempts"]

        attempt_history.extend(
            result["attempt_history"]
        )


        # Return immediately if successful

        if result["success"]:

            return create_fallback_result(

                success=True,

                primary_model=primary_model,

                selected_model=model,

                response=result["response"],

                total_attempts=total_attempts,

                attempted_models=attempted_models,

                attempt_history=attempt_history,

                termination_reason="success",

            )


        # Store the most recent error

        last_error = result["error"]


        # Stop if fallback is not allowed

        if not last_error["fallback_allowed"]:

            return create_fallback_result(

                success=False,

                primary_model=primary_model,

                error=last_error,

                total_attempts=total_attempts,

                attempted_models=attempted_models,

                attempt_history=attempt_history,

                termination_reason="non_retryable_error",

            )


    # Determine why execution stopped

    if total_attempts >= max_total_attempts:

        termination_reason = (
            "attempt_budget_exhausted"
        )

    else:

        termination_reason = (
            "all_models_exhausted"
        )


    # No model succeeded

    return create_fallback_result(

        success=False,

        primary_model=primary_model,

        error=last_error,

        total_attempts=total_attempts,

        attempted_models=attempted_models,

        attempt_history=attempt_history,

        termination_reason=termination_reason,

    )
