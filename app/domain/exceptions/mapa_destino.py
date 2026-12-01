"""Errores del mapa del destino (HU-17).

El identificador inválido (400) y el destino inexistente o inactivo (404)
reutilizan los errores de la ficha del destino (HU-16).
"""

_NO_FUE_POSIBLE = "No fue posible consultar el mapa del destino"


class PersistenciaMapaDestinoError(Exception):
    """La base de datos no está disponible."""

    def __init__(self) -> None:
        super().__init__(_NO_FUE_POSIBLE)


class ProveedorMapaDestinoNoDisponibleError(Exception):
    """API_GoogleMaps (TEC-05) no respondió o devolvió un error."""

    def __init__(self) -> None:
        super().__init__(f"{_NO_FUE_POSIBLE}: el proveedor de mapas no responde")
