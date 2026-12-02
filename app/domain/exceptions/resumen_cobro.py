"""Errores del resumen de cobro (HU-59).

La reserva inexistente o ajena reutiliza ``ReservaNoEncontradaError`` con el
mensaje de esta historia, y el paquete sin costos, ``PrecioNoDisponibleError``.
"""


class IdentificadorReservaCobroInvalidoError(Exception):
    def __init__(self) -> None:
        super().__init__("El identificador de la reserva no es válido")


class PersistenciaResumenCobroError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible consultar el resumen de cobro")
