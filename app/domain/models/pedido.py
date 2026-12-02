from dataclasses import dataclass, field
from typing import Any


MENSAJE_PEDIDO_CREADO = "Pedido creado exitosamente en estado borrador"
MENSAJE_PEDIDO_CONFIRMADO = "Pedido confirmado exitosamente"


@dataclass(frozen=True)
class RegistrarPedidoCreate:
    """Datos tal como llegan; el caso de uso los valida.

    ``items`` es una lista de dicts con ``id_item`` y ``cantidad``.
    """

    id_restaurante: Any = None
    items: Any = None
    id_reserva: Any = None


@dataclass(frozen=True)
class ItemPedidoData:
    id_item: int
    nombre: str
    cantidad: int
    precio_unitario: int | float


@dataclass(frozen=True)
class PedidoData:
    id_pedido: int
    id_restaurante: int
    estado: str
    items: list[ItemPedidoData] = field(default_factory=list)
    total: int | float = 0


@dataclass(frozen=True)
class PedidoResponse:
    mensaje: str
    data: PedidoData
    success: bool = True
