from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return response

    detail = response.data
    response.data = {
        "ok": False,
        "status": response.status_code,
        "errors": detail,
    }
    return response
