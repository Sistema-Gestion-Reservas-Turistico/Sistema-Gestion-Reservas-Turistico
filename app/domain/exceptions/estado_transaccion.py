"""Errores de la consulta del estado de una transacción (HU-56)."""


class IdentificadorTransaccionInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador de la transacción no es válido")


class TransaccionDelClienteNoEncontradaError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe una transacción del cliente con el identificador indicado")


class PersistenciaEstadoTransaccionError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar el estado de la transacción")
