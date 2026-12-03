"""Errores de la consulta de recibos de pago (HU-60)."""


class ParametroPaginacionRecibosInvalidoError(Exception):
    """pagina o tamano no son enteros mayores a 0 (400)."""

    def __init__(self, parametro: str) -> None:
        super().__init__(f"El parámetro {parametro} debe ser un entero mayor a 0")


class PersistenciaRecibosPagoError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar los recibos de pago")
