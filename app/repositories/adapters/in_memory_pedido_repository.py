from dataclasses import replace
from threading import Lock

from app.domain.entities.pedido import ESTADO_PEDIDO_CONFIRMADO, Pedido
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
