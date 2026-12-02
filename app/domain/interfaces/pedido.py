from abc import ABC, abstractmethod

from app.domain.entities.pedido import ItemPedido, Pedido


class PedidoRepository(ABC):
    @abstractmethod
    def registrar(self, pedido: Pedido) -> Pedido:
        """Asigna el id y guarda."""
        raise NotImplementedError

    @abstractmethod
    def obtener(self, id_pedido: int) -> Pedido | None:
        raise NotImplementedError

    @abstractmethod
    def guardar_preferencias(self, id_pedido: int, item: ItemPedido) -> Pedido:
        """HU-42: reemplaza el ítem (con sus preferencias), de forma atómica.

        Lanza ``PedidoNoModificableError`` si el pedido ya no está en BORRADOR.
        """
        raise NotImplementedError

    @abstractmethod
    def confirmar(self, id_pedido: int) -> Pedido:
        """BORRADOR -> CONFIRMADO, de forma atómica.

        Lanza ``PedidoNoModificableError`` si ya no está en BORRADOR.
        """
        raise NotImplementedError
