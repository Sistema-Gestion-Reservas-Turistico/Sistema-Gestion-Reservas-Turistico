from dataclasses import replace
from threading import Lock

from app.domain.entities.pedido import ESTADO_PEDIDO_CONFIRMADO, ItemPedido, Pedido
from app.domain.exceptions.pedido import PedidoNoEncontradoError, PedidoNoModificableError
from app.domain.interfaces.pedido import PedidoRepository


class InMemoryPedidoRepository(PedidoRepository):
    def __init__(self) -> None:
        self._pedidos: dict[int, Pedido] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def registrar(self, pedido: Pedido) -> Pedido:
        with self._lock:
            registrado = replace(pedido, id_pedido=self._siguiente_id)
            self._pedidos[registrado.id_pedido] = registrado
            self._siguiente_id += 1
            return registrado

    def obtener(self, id_pedido: int) -> Pedido | None:
        with self._lock:
            return self._pedidos.get(id_pedido)

    def guardar_preferencias(self, id_pedido: int, item: ItemPedido) -> Pedido:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: una confirmación
            # simultánea no deja colar preferencias en un pedido CONFIRMADO.
            pedido = self._pedidos.get(id_pedido)
            if pedido is None:
                raise PedidoNoEncontradoError()
            if not pedido.admite_cambios:
                raise PedidoNoModificableError()
            items = tuple(item if i.id_item == item.id_item else i for i in pedido.items)
            actualizado = replace(pedido, items=items)
            self._pedidos[id_pedido] = actualizado
            return actualizado

    def confirmar(self, id_pedido: int) -> Pedido:
        with self._lock:
            # Revisar y cambiar bajo el mismo lock: una personalización
            # simultánea (HU-42) no puede colarse tras la confirmación.
            pedido = self._pedidos.get(id_pedido)
            if pedido is None:
                raise PedidoNoEncontradoError()
            if not pedido.admite_cambios:
                raise PedidoNoModificableError()
            confirmado = replace(pedido, estado=ESTADO_PEDIDO_CONFIRMADO)
            self._pedidos[id_pedido] = confirmado
            return confirmado
