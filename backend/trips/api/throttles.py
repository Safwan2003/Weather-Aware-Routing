from rest_framework.throttling import AnonRateThrottle


class AnalyzeThrottle(AnonRateThrottle):
    scope = "analyze"


class HeatmapThrottle(AnonRateThrottle):
    scope = "heatmap"


class GeocodeThrottle(AnonRateThrottle):
    scope = "geocode"
