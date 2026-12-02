"""Restaurantes aliados y plan de alimentación del paquete (HU-49).

El módulo de Alimentación aún no existe como servicio aparte: aquí está lo
mínimo que necesita el paquete, el restaurante con su menú y el plan.
"""

from dataclasses import dataclass


ESTADO_RESTAURANTE_ACTIVO = "ACTIVO"
ESTADO_ITEM_DISPONIBLE = "DISPONIBLE"
ESTADO_PLAN_ASIGNADO = "ASIGNADO"


@dataclass(frozen=True)
class ItemMenu:
    nombre: str
    tipo_alimentacion: str  # código de TIPO_ALIMENTACION
    estado: str = ESTADO_ITEM_DISPONIBLE  # DISPONIBLE | AGOTADO


@dataclass(frozen=True)
class Restaurante:
    id_restaurante: int
    nombre: str
    menu: tuple[ItemMenu, ...] = ()
    estado: str = ESTADO_RESTAURANTE_ACTIVO

    @property
    def activo(self) -> bool:
        return self.estado == ESTADO_RESTAURANTE_ACTIVO

    def tiene_disponible(self, tipo_alimentacion: str) -> bool:
        return any(
            item.estado == ESTADO_ITEM_DISPONIBLE
            and item.tipo_alimentacion.casefold() == tipo_alimentacion.casefold()
            for item in self.menu
        )


@dataclass(frozen=True)
class PlanAlimentacion:
    """Restaurante, tipo de alimentación y días que cubre en un paquete."""

    id_paquete: int
    id_restaurante: int
    tipo_alimentacion: str
    dias: int
    estado_asignacion: str = ESTADO_PLAN_ASIGNADO
