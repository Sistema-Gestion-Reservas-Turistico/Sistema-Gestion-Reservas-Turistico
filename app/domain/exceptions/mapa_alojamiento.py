"""Errores del mapa del alojamiento (HU-31).

El identificador inválido (400) y el alojamiento inexistente o inactivo (404)
reutilizan los errores de la ficha del alojamiento (HU-33).
"""

_NO_FUE_POSIBLE = "No fue posible consultar el mapa del alojamiento"


class PersistenciaMapaAlojamientoError(Exception):
    """La base de datos no está disponible."""

    def __init__(self) -> None:
        super().__init__(_NO_FUE_POSIBLE)


class ProveedorMapaAlojamientoNoDisponibleError(Exception):
    """API_GoogleMaps (TEC-05) no respondió o devolvió un error."""

    def __init__(self) -> None:
        super().__init__(f"{_NO_FUE_POSIBLE}: el proveedor de mapas no responde")
