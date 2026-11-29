"""Adaptador de API_GoogleMaps (TEC-05) usando la Routes API.

La llave se envía en la cabecera ``X-Goog-Api-Key`` desde el backend; nunca
forma parte de la respuesta. La ``url_mapa`` usa el formato público de
Google Maps (``/maps/dir/?api=1``), que no necesita llave.
"""

import json
import math
from collections.abc import Callable, Sequence
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.domain.entities.ruta_transporte import ParadaRuta
from app.domain.exceptions.mapa_ruta import ProveedorMapasNoDisponibleError
from app.domain.interfaces.ruta_transporte import ProveedorMapas
from app.domain.models.mapa_ruta import TrazadoRuta


URL_ROUTES_API = "https://routes.googleapis.com/directions/v2:computeRoutes"
URL_MAPA_PUBLICO = "https://www.google.com/maps/dir/"


def construir_url_mapa(paradas: Sequence[ParadaRuta]) -> str:
    """URL de Google Maps con origen, destino y paradas intermedias."""

    def punto(parada: ParadaRuta) -> str:
        return f"{parada.latitud},{parada.longitud}"

    parametros = {
        "api": "1",
        "origin": punto(paradas[0]),
        "destination": punto(paradas[-1]),
        "travelmode": "driving",
    }
    if len(paradas) > 2:
        parametros["waypoints"] = "|".join(punto(p) for p in paradas[1:-1])
    return f"{URL_MAPA_PUBLICO}?{urlencode(parametros)}"


class GoogleMapsProveedorMapas(ProveedorMapas):
    def __init__(
        self,
        api_key: str,
        timeout_segundos: float = 5.0,
        abrir_url: Callable = urlopen,
    ) -> None:
        self._api_key = api_key
        self._timeout = timeout_segundos
        self._abrir_url = abrir_url  # se reemplaza en las pruebas

    def trazar_ruta(self, paradas: Sequence[ParadaRuta]) -> TrazadoRuta:
        try:
            ruta = self._consultar(paradas)["routes"][0]
            metros = float(ruta["distanceMeters"])
            segundos = float(str(ruta["duration"]).removesuffix("s"))
        except Exception as error:
            # Timeout, error HTTP, JSON inválido o respuesta sin rutas.
            raise ProveedorMapasNoDisponibleError() from error

        return TrazadoRuta(
            distancia_km=round(metros / 1000, 1),
            duracion_estimada_min=math.ceil(segundos / 60),
            url_mapa=construir_url_mapa(paradas),
        )

    def _consultar(self, paradas: Sequence[ParadaRuta]) -> dict:
        def ubicacion(parada: ParadaRuta) -> dict:
            return {
                "location": {
                    "latLng": {"latitude": parada.latitud, "longitude": parada.longitud}
                }
            }

        cuerpo = {
            "origin": ubicacion(paradas[0]),
            "destination": ubicacion(paradas[-1]),
            "intermediates": [ubicacion(p) for p in paradas[1:-1]],
            "travelMode": "DRIVE",
        }
        solicitud = Request(
            URL_ROUTES_API,
            data=json.dumps(cuerpo).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "X-Goog-Api-Key": self._api_key,
                "X-Goog-FieldMask": "routes.distanceMeters,routes.duration",
            },
        )
        with self._abrir_url(solicitud, timeout=self._timeout) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
