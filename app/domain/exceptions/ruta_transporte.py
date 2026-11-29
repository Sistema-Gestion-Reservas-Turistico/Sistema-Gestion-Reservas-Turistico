"""Errores de NEW-03 (gestión de rutas).

La ruta inexistente y el identificador inválido reutilizan los de HU-26
(``app/domain/exceptions/mapa_ruta.py``) para que el mensaje sea el mismo.
"""


class DatosRutaInvalidosError(Exception):
    """La ruta o una de sus paradas no cumple una regla (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class RutaDuplicadaError(Exception):
    def __init__(self) -> None:
        super().__init__("Ya existe una ruta con el mismo nombre para el destino")


class PersistenciaRutaError(Exception):
    """La base de datos no está disponible. El mensaje depende de la operación."""

    REGISTRAR = "No fue posible registrar la ruta"
    ACTUALIZAR = "No fue posible actualizar la ruta"

    def __init__(self, mensaje: str = REGISTRAR) -> None:
        super().__init__(mensaje)
