"""Errores de la búsqueda de destinos cercanos (HU-20)."""


REFERENCIA_INCOMPLETA = "Debe indicar la latitud y la longitud de referencia"


class ParametroCercaniaInvalidoError(Exception):
    """Un parámetro falta o está fuera de rango (400). El mensaje lo nombra."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class PersistenciaDestinosCercanosError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los destinos cercanos")
