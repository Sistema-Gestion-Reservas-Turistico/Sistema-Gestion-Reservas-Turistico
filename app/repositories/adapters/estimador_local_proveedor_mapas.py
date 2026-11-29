"""Proveedor de mapas para desarrollo y pruebas, sin llamar a Google.

Se usa cuando no hay ``GOOGLE_MAPS_API_KEY`` configurada. Estima la
distancia por carretera a partir de la distancia en línea recta entre
paradas y una velocidad promedio de montaña.
"""

import math
from collections.abc import Sequence

from app.domain.entities.ruta_transporte import ParadaRuta
from app.domain.interfaces.ruta_transporte import ProveedorMapas
from app.domain.models.mapa_ruta import TrazadoRuta
from app.repositories.adapters.google_maps_proveedor_mapas import construir_url_mapa


_RADIO_TIERRA_KM = 6371.0
_FACTOR_CARRETERA = 1.5  # las vías de montaña son ~50 % más largas que la recta
_VELOCIDAD_PROMEDIO_KMH = 33.0


def distancia_linea_recta_km(a: ParadaRuta, b: ParadaRuta) -> float:
    """Distancia haversine entre dos paradas."""
    lat1, lon1, lat2, lon2 = map(
        math.radians, (a.latitud, a.longitud, b.latitud, b.longitud)
    )
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * _RADIO_TIERRA_KM * math.asin(math.sqrt(h))


class EstimadorLocalProveedorMapas(ProveedorMapas):
    def trazar_ruta(self, paradas: Sequence[ParadaRuta]) -> TrazadoRuta:
        recta = sum(
            distancia_linea_recta_km(a, b) for a, b in zip(paradas, paradas[1:])
        )
        distancia = recta * _FACTOR_CARRETERA
        return TrazadoRuta(
            distancia_km=round(distancia, 1),
            duracion_estimada_min=math.ceil(distancia / _VELOCIDAD_PROMEDIO_KMH * 60),
            url_mapa=construir_url_mapa(paradas),
        )
