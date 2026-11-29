class DatosAlojamientoInvalidosError(Exception):
    """Un campo del alojamiento falta o no cumple una regla (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class IdentificadorAlojamientoInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador del alojamiento no es válido")


class MunicipioHabilitadoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "No existe un municipio habilitado con el identificador indicado"
        )


class AlojamientoNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un alojamiento con el identificador indicado")


class AlojamientoDuplicadoError(Exception):
    def __init__(self) -> None:
        super().__init__(
            "Ya existe un alojamiento con el mismo nombre en el municipio"
        )


class PersistenciaAlojamientoError(Exception):
    """La base de datos no está disponible. El mensaje depende de la operación."""

    REGISTRAR = "No fue posible registrar el alojamiento"
    ACTUALIZAR = "No fue posible actualizar el alojamiento"

    def __init__(self, mensaje: str = REGISTRAR) -> None:
        super().__init__(mensaje)
