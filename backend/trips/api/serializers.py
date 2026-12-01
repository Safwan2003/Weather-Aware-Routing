from __future__ import annotations

from datetime import timezone

from rest_framework import serializers

from ..domain.models import Place
from ..domain.sampling import ALLOWED_INTERVALS
from ..providers import geocoding


class PlaceField(serializers.Field):
    """Accepts ``"Chicago, IL"`` (geocoded server-side) or ``{lat, lon, label}``."""

    def to_internal_value(self, data):
        if isinstance(data, str):
            if not data.strip():
                raise serializers.ValidationError("Place is required.")
            return geocoding.resolve(data)
        if isinstance(data, dict):
            try:
                lat, lon = float(data["lat"]), float(data["lon"])
            except (KeyError, TypeError, ValueError):
                raise serializers.ValidationError("Place needs numeric 'lat' and 'lon'.")
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise serializers.ValidationError("Coordinates out of range.")
            return Place(lat, lon, str(data.get("label", "")))
        raise serializers.ValidationError("Place must be text or an object with lat/lon.")

    def to_representation(self, value):  # pragma: no cover - output built manually
        return {"lat": value.lat, "lon": value.lon, "label": value.label}


class AnalyzeRequest(serializers.Serializer):
    origin = PlaceField()
    destination = PlaceField()
    departure = serializers.DateTimeField()
    load_lbs = serializers.FloatField(min_value=0, max_value=200_000)
    interval_miles = serializers.ChoiceField(choices=ALLOWED_INTERVALS, default=25)

    def validate_interval_miles(self, v):
        return int(v)

    def validate_departure(self, v):
        # A naive datetime is interpreted as UTC by DRF's default; make that explicit.
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)

    def validate(self, attrs):
        if attrs["origin"].latlon == attrs["destination"].latlon:
            raise serializers.ValidationError("Origin and destination must differ.")
        return attrs


class HeatmapRequest(serializers.Serializer):
    points = serializers.ListField(
        child=serializers.ListField(child=serializers.FloatField(), min_length=2, max_length=2),
        min_length=1, max_length=150)
    start = serializers.DateTimeField()
    load_lbs = serializers.FloatField(min_value=0, max_value=200_000)
