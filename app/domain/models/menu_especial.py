from dataclasses import dataclass
from typing import Any


MENSAJE_MENU_ESPECIAL_PROGRAMADO = "Menú especial programado exitosamente"


@dataclass(frozen=True)
class ProgramarMenuEspecialCreate:
    """Datos tal como llegan; el caso de uso los valida.

    ``items`` es una lista de dicts con ``id_item`` y ``precio_especial``.
    """

    id_restaurante: Any = None
    nombre: Any = None
    fecha_inicio: Any = None
    fecha_fin: Any = None
    items: Any = None


@dataclass(frozen=True)
class MenuEspecialData:
    id_menu_especial: int
    id_restaurante: int
    nombre: str
    fecha_inicio: str  # YYYY-MM-DD
    fecha_fin: str  # YYYY-MM-DD
    total_items: int
    estado: str


@dataclass(frozen=True)
class MenuEspecialResponse:
    mensaje: str
    data: MenuEspecialData
    success: bool = True
