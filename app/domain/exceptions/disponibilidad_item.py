"""Errores del control de disponibilidad de ítems de la carta (HU-45)."""


class DatosDisponibilidadInvalidosError(Exception):
    """Identificador, disponible o motivo inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ItemCartaNoEncontradoError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe un ítem de carta con el identificador indicado")


class PersistenciaDisponibilidadError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible actualizar la disponibilidad del ítem")
