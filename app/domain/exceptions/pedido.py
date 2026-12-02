"""Errores del registro y la confirmación de pedidos (NEW-06).

El restaurante inexistente o inactivo reutiliza
``RestauranteActivoNoEncontradoError`` de HU-44.
"""

MENSAJE_ITEM_NO_DISPONIBLE = "Uno de los ítems seleccionados no está disponible"


class DatosPedidoInvalidosError(Exception):
    """Restaurante, ítems, cantidades o reserva inválidos (400)."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class ItemNoDisponibleError(Exception):
    """Un ítem está PAUSADO (HU-45) o AGOTADO (409)."""

    def __init__(self, id_item: int, estado: str) -> None:
        super().__init__(f"{MENSAJE_ITEM_NO_DISPONIBLE}: el ítem {id_item} está {estado}")


class ReservaPedidoNoEncontradaError(Exception):
    def __init__(self) -> None:
        super().__init__("No existe una reserva del cliente con el identificador indicado")


class ReservaPedidoCanceladaError(Exception):
    def __init__(self) -> None:
        super().__init__("La reserva indicada está cancelada")


class PedidoNoEncontradoError(Exception):
    """El pedido no existe o es de otro cliente (404)."""

    def __init__(self, mensaje: str = "No existe un pedido del cliente con el identificador indicado") -> None:
        super().__init__(mensaje)


class PedidoNoModificableError(Exception):
    def __init__(self) -> None:
        super().__init__("El pedido ya fue confirmado y no admite cambios")


class PersistenciaPedidoError(Exception):
    def __init__(self, mensaje: str = "No fue posible registrar el pedido") -> None:
        super().__init__(mensaje)
