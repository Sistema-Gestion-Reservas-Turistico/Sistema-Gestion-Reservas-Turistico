from dataclasses import dataclass, field
from typing import Any


MENSAJE_PREFERENCIAS_REGISTRADAS = "Preferencias del pedido registradas exitosamente"
MENSAJE_PEDIDO_NO_ENCONTRADO = "No existe el pedido indicado para el cliente autenticado"


@dataclass(frozen=True)
class RegistrarPreferenciasCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_item: Any = None
    ingredientes_excluidos: Any = None
    ingredientes_agregados: Any = None
    alergias: Any = None


@dataclass(frozen=True)
class PreferenciasPedidoData:
    id_pedido: int
    id_item: int
    ingredientes_excluidos: list[str] = field(default_factory=list)
    ingredientes_agregados: list[str] = field(default_factory=list)
    alergias: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)
    estado_pedido: str = ""


@dataclass(frozen=True)
class PreferenciasPedidoResponse:
    mensaje: str
    data: PreferenciasPedidoData
    success: bool = True
