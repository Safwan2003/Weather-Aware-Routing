from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler


def exception_handler(exc, context):
    """Flatten DRF validation errors into ``{"error": "..."}`` like every other failure."""
    resp = drf_handler(exc, context)
    if resp is None:
        return None
    detail = resp.data
    if isinstance(detail, dict):
        parts = []
        for k, v in detail.items():
            msg = v[0] if isinstance(v, (list, tuple)) and v else v
            parts.append(str(msg) if k in ("detail", "non_field_errors") else f"{k}: {msg}")
        message = "; ".join(parts)
    else:
        message = str(detail)
    return Response({"error": message}, status=resp.status_code)
