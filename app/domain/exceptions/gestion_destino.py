"""Errores del registro (POST) y la edición (PUT) de destinos (NEW-01)."""


SIN_TIPOS_TURISMO = "Debe indicar al menos un tipo de turismo"


class DatosDestinoInvalidosError(Exception):
    """Un campo del destino falta o no cumple una regla (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class DestinoDuplicadoError(Exception):
    def __init__(self) -> None:
        super().__init__("Ya existe un destino con el mismo nombre en el municipio")


class PersistenciaDestinoError(Exception):
    """La base de datos no está disponible. El mensaje depende de la operación."""

    REGISTRAR = "No fue posible registrar el destino"
    ACTUALIZAR = "No fue posible actualizar el destino"

    def __init__(self, mensaje: str = REGISTRAR) -> None:
        super().__init__(mensaje)
