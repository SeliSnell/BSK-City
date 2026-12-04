from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import exception_handler


def success_response(data=None, message="Operation completed successfully", status_code=status.HTTP_200_OK):
    """
    Standard successful API response envelope.
    {
      "message": "Operation completed successfully",
      "data": {},
      "errors": null
    }
    """
    return Response(
        {
            "message": message,
            "data": data if data is not None else {},
            "errors": None,
        },
        status=status_code,
    )


def error_response(message="Unable to complete operation", errors=None, status_code=status.HTTP_400_BAD_REQUEST):
    """
    Standard failed API response envelope.
    {
      "message": "Unable to complete operation",
      "data": null,
      "errors": {}
    }
    """
    return Response(
        {
            "message": message,
            "data": None,
            "errors": errors if errors is not None else {},
        },
        status=status_code,
    )


def custom_exception_handler(exc, context):
    """
    Custom exception handler to guarantee consistent JSON response format
    for all DRF errors (validation, authentication, permission, 404, etc.).
    """
    response = exception_handler(exc, context)

    if response is not None:
        message = "An error occurred while processing the request"
        errors = response.data

        # Detect specific standard error keys
        if isinstance(errors, dict):
            if "detail" in errors:
                message = str(errors["detail"])
                errors = {"detail": str(errors["detail"])}
            elif "non_field_errors" in errors:
                message = errors["non_field_errors"][0]
            else:
                message = "Validation error"
        elif isinstance(errors, list):
            message = errors[0] if errors else message

        response.data = {
            "message": message,
            "data": None,
            "errors": errors,
        }

    return response

