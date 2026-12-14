"""Shared metric coordinates; scene footprints remain planar for compatibility."""

import math


def node_position(node):
    """Return (x, y, z) in metres. Existing 2D nodes default to elevation zero.

    Floor is descriptive, not a distance: upper floors need a measured/estimated
    elevation_m and explicit stairs/ramp/elevator edges.
    """
    x, y = node["position_m"]
    return x, y, node.get("elevation_m", 0.0)


def geographic_to_local(latitude, longitude, *, origin_latitude, origin_longitude,
                        elevation_m=0.0):
    """Campus-scale equirectangular projection: x east, y north, z elevation.

    All campuses must document their own shared origin. This approximation is
    for small campus extents, not navigation across a city or between campuses.
    """
    values = (latitude, longitude, origin_latitude, origin_longitude, elevation_m)
    if not all(type(value) in (int, float) and math.isfinite(value) for value in values):
        raise ValueError("Coordinates must be finite numbers")
    if not (-90 < latitude < 90 and -90 < origin_latitude < 90
            and -180 <= longitude <= 180 and -180 <= origin_longitude <= 180):
        raise ValueError("Invalid geographic coordinate range (polar origins unsupported)")
    radius = 6371008.8
    x = radius * math.radians(longitude - origin_longitude) * math.cos(math.radians(origin_latitude))
    y = radius * math.radians(latitude - origin_latitude)
    return x, y, elevation_m
