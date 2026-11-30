"""Distancia en línea recta entre dos puntos de la Tierra."""

import math


RADIO_TIERRA_KM = 6371.0


def distancia_haversine_km(
    latitud_1: float, longitud_1: float, latitud_2: float, longitud_2: float
) -> float:
    """Distancia ortodrómica (fórmula de haversine) en kilómetros."""
    lat1, lon1, lat2, lon2 = map(
        math.radians, (latitud_1, longitud_1, latitud_2, longitud_2)
    )
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * RADIO_TIERRA_KM * math.asin(math.sqrt(min(1.0, h)))
