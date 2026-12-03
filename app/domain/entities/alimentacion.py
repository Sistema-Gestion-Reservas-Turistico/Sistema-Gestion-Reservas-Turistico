"""Restaurantes aliados y plan de alimentación del paquete (HU-49).

El módulo de Alimentación aún no existe como servicio aparte: aquí está lo
mínimo que necesita el paquete, el restaurante con su menú y el plan.
"""

from dataclasses import dataclass
from datetime import datetime


ESTADO_RESTAURANTE_ACTIVO = "ACTIVO"
ESTADO_ITEM_DISPONIBLE = "DISPONIBLE"
ESTADO_ITEM_PAUSADO = "PAUSADO"  # lo pausa el restaurante (HU-45)
ESTADO_PLAN_ASIGNADO = "ASIGNADO"

# HU-41: tipos de ítem de la carta.
TIPO_ITEM_PLATILLO = "PLATILLO"
TIPO_ITEM_BEBIDA = "BEBIDA"
TIPO_ITEM_COMBO = "COMBO"
TIPOS_ITEM = (TIPO_ITEM_PLATILLO, TIPO_ITEM_BEBIDA, TIPO_ITEM_COMBO)
MINIMO_COMPONENTES_COMBO = 2


@dataclass(frozen=True)
class ItemMenu:
    nombre: str
    tipo_alimentacion: str  # código de TIPO_ALIMENTACION
    estado: str = ESTADO_ITEM_DISPONIBLE  # DISPONIBLE | AGOTADO | PAUSADO
    # Carta (HU-43): etiquetas de dieta son códigos de RESTRICCION_ALIMENTARIA (HU-41).
    id_item: int = 0
    precio: float = 0.0
    etiquetas_dieta: tuple[str, ...] = ()
    alergenos: tuple[str, ...] = ()
    # HU-42: ingredientes que el cliente puede pedir que se excluyan.
    ingredientes: tuple[str, ...] = ()
    # HU-41: registro desde la carta.
    tipo_item: str = TIPO_ITEM_PLATILLO
    descripcion: str = ""
    ingredientes_adicionales: tuple[str, ...] = ()  # se suman a los adicionales de la carta (HU-42)
    componentes: tuple[int, ...] = ()  # solo COMBO: id_item del mismo restaurante
    imagen_url: str | None = None
    orden: int = 0  # posición en la carta (1 = primero); 0 = sin posición definida
    # HU-45: último cambio de disponibilidad y su motivo.
    motivo_disponibilidad: str | None = None
    fecha_actualizacion: datetime | None = None

    @property
    def contiene_alergenos(self) -> bool:
        """HU-41 exige alergenos con al menos un valor si el ítem los contiene."""
        return bool(self.alergenos)

    def mismo_nombre_y_tipo(self, nombre: str, tipo_item: str) -> bool:
        return self.tipo_item == tipo_item and self.nombre.strip().casefold() == nombre.strip().casefold()

    @property
    def disponible(self) -> bool:
        return self.estado == ESTADO_ITEM_DISPONIBLE

    def tiene_etiqueta(self, codigo: str) -> bool:
        return any(e.casefold() == codigo.casefold() for e in self.etiquetas_dieta)


@dataclass(frozen=True)
class Restaurante:
    id_restaurante: int
    nombre: str
    menu: tuple[ItemMenu, ...] = ()
    estado: str = ESTADO_RESTAURANTE_ACTIVO
    # HU-42: ingredientes adicionales que la carta permite agregar a cualquier platillo.
    adicionales: tuple[str, ...] = ()

    @property
    def activo(self) -> bool:
        return self.estado == ESTADO_RESTAURANTE_ACTIVO

    def tiene_disponible(self, tipo_alimentacion: str) -> bool:
        return any(
            item.disponible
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
