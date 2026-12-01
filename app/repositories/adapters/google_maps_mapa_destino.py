"""Adaptadores de API_GoogleMaps (TEC-05) para ubicar un destino (HU-17).

- ``GoogleMapsMapaDestino`` consume la Geocoding API (geocodificación
  inversa) enviando latitud y longitud: así se confirma que el proveedor
  responde para ese punto. La llave viaja solo del backend a Google.
- ``MapaDestinoLocal`` se usa cuando no hay ``GOOGLE_MAPS_API_KEY``
  configurada (desarrollo y pruebas), como el estimador local de HU-26.

En ambos la ``url_mapa`` usa el formato público de Google Maps, que no
necesita llave: ``https://www.google.com/maps?q=<latitud>,<longitud>``.
"""

import json
from collections.abc import Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino


URL_GEOCODING_API = "https://maps.googleapis.com/maps/api/geocode/json"
URL_MAPA_PUNTO = "https://www.google.com/maps"
# ZERO_RESULTS solo indica que no hay dirección cercana (p. ej. en plena
# reserva natural): el punto se puede mostrar igual.
_ESTADOS_VALIDOS = {"OK", "ZERO_RESULTS"}


def construir_url_mapa_punto(latitud: float, longitud: float) -> str:
    return f"{URL_MAPA_PUNTO}?q={latitud},{longitud}"


class GoogleMapsMapaDestino(ProveedorMapaDestino):
    def __init__(
        self,
        api_key: str,
        timeout_segundos: float = 5.0,
        abrir_url: Callable = urlopen,
    ) -> None:
        self._api_key = api_key
        self._timeout = timeout_segundos
        self._abrir_url = abrir_url  # se reemplaza en las pruebas

    def generar_url_mapa(self, latitud: float, longitud: float) -> str:
        try:
            estado = self._consultar(latitud, longitud)["status"]
        except Exception as error:
            # Timeout, error HTTP o JSON inválido.
            raise ProveedorMapaDestinoNoDisponibleError() from error
        if estado not in _ESTADOS_VALIDOS:
            # REQUEST_DENIED, OVER_QUERY_LIMIT, UNKNOWN_ERROR...
            raise ProveedorMapaDestinoNoDisponibleError()
        return construir_url_mapa_punto(latitud, longitud)

    def _consultar(self, latitud: float, longitud: float) -> dict:
        consulta = urlencode({"latlng": f"{latitud},{longitud}", "key": self._api_key})
        solicitud = Request(f"{URL_GEOCODING_API}?{consulta}", method="GET")
        with self._abrir_url(solicitud, timeout=self._timeout) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))


class MapaDestinoLocal(ProveedorMapaDestino):
    def generar_url_mapa(self, latitud: float, longitud: float) -> str:
        return construir_url_mapa_punto(latitud, longitud)
