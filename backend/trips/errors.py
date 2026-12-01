class TripError(Exception):
    """Base class; ``status`` maps to the HTTP status returned by the API."""
    status = 400


class UnroutableError(TripError):
    status = 422


class ForecastRangeError(TripError):
    status = 422


class UpstreamError(TripError):
    status = 502
