from abc import ABC, abstractmethod


class ProveedorMapaDestino(ABC):
    """Puerto hacia API_GoogleMaps (TEC-05) para ubicar un punto (HU-17).

    Es aparte de ``ProveedorMapas`` (rutas, HU-26) porque ubicar un destino
    solo necesita una posición. La llave del proveedor vive solo en el
    adaptador; el frontend recibe únicamente la url_mapa.
    """

    @abstractmethod
    def generar_url_mapa(self, latitud: float, longitud: float) -> str:
        """URL del mapa interactivo centrado en el punto.

        Lanza ``ProveedorMapaDestinoNoDisponibleError`` si el proveedor no
        responde.
        """
        raise NotImplementedError
