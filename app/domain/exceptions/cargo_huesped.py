"""Errores del registro de cargos del huésped (HU-37)."""


class DatosCargoInvalidosError(Exception):
    """Identificador, concepto o monto inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class HuespedDelGuiaNoEncontradoError(Exception):
    """El huésped no existe o no es de un tour del guía (404)."""

    def __init__(self) -> None:
        super().__init__("No existe un huésped de sus tours con el identificador indicado")


class EstadoCuentaCerradoError(Exception):
    def __init__(self) -> None:
        super().__init__("El estado de cuenta del huésped está cerrado")


class PersistenciaCargoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible registrar el cargo del huésped")
