"""Pedido de un cliente a un restaurante aliado (NEW-06).

Se crea en BORRADOR, donde el cliente puede personalizarlo (HU-42); al
confirmarlo pasa a CONFIRMADO y ya no admite cambios.
"""

from dataclasses import dataclass


ESTADO_PEDIDO_BORRADOR = "BORRADOR"
ESTADO_PEDIDO_CONFIRMADO = "CONFIRMADO"


@dataclass(frozen=True)
class ItemPedido:
    id_item: int
    nombre: str
    cantidad: int
    precio_unitario: float  # el especial vigente (HU-44) o el regular, al crear el pedido
    # Preferencias del cliente (HU-42), solo mientras el pedido está en BORRADOR.
    ingredientes_excluidos: tuple[str, ...] = ()
    ingredientes_agregados: tuple[str, ...] = ()
    alergias: tuple[str, ...] = ()

    @property
    def subtotal(self) -> float:
        return self.cantidad * self.precio_unitario


@dataclass(frozen=True)
class Pedido:
    id_pedido: int
    id_cliente: int
    id_restaurante: int
    items: tuple[ItemPedido, ...]
    id_reserva: int | None = None
    estado: str = ESTADO_PEDIDO_BORRADOR

    @property
    def total(self) -> float:
        return sum(item.subtotal for item in self.items)

    @property
    def admite_cambios(self) -> bool:
        """HU-42 solo personaliza pedidos en BORRADOR (409 si no)."""
        return self.estado == ESTADO_PEDIDO_BORRADOR

    def pertenece_a(self, id_cliente: int) -> bool:
        return self.id_cliente == id_cliente
