"""Menú especial con precios por temporada de un restaurante aliado (HU-44).

El estado guardado lo actualiza la tarea programada (TEC-08); ``estado_en``
lo calcula con las fechas, así la carta (HU-43) muestra el precio correcto
aunque la tarea aún no haya corrido ese día.
"""

from dataclasses import dataclass
from datetime import date


ESTADO_MENU_PROGRAMADO = "PROGRAMADO"
ESTADO_MENU_VIGENTE = "VIGENTE"
ESTADO_MENU_VENCIDO = "VENCIDO"


@dataclass(frozen=True)
class PrecioEspecialItem:
    id_item: int
    precio_especial: float


@dataclass(frozen=True)
class MenuEspecial:
    id_menu_especial: int
    id_restaurante: int
    nombre: str
    fecha_inicio: date
    fecha_fin: date
    items: tuple[PrecioEspecialItem, ...]
    estado: str = ESTADO_MENU_PROGRAMADO

    def estado_en(self, hoy: date) -> str:
        if hoy > self.fecha_fin:
            return ESTADO_MENU_VENCIDO
        if hoy >= self.fecha_inicio:
            return ESTADO_MENU_VIGENTE
        return ESTADO_MENU_PROGRAMADO

    def se_cruza_con(self, inicio: date, fin: date) -> bool:
        return self.fecha_inicio <= fin and inicio <= self.fecha_fin

    def precio_de(self, id_item: int) -> float | None:
        return next((i.precio_especial for i in self.items if i.id_item == id_item), None)
