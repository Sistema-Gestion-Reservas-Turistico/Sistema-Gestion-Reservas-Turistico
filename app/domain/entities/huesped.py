"""Huésped de un tour, su habitación (HU-38) y los cargos de su estado de
cuenta (HU-37).

Versión mínima mientras no existan las historias que crean huéspedes, que
abren o cierran el estado de cuenta (MOD-09, HU-59) y que gestionan la
limpieza (HU-39): cada huésped es de un paquete, lo acompaña un guía, ocupa
una habitación física con las personas de su grupo y tiene su estado de
cuenta ABIERTA o CERRADA.
"""

from dataclasses import dataclass
from datetime import datetime


ESTADO_CUENTA_ABIERTA = "ABIERTA"
ESTADO_CUENTA_CERRADA = "CERRADA"
MONEDA_CARGOS = "COP"

OCUPACION_LIBRE = "LIBRE"
OCUPACION_OCUPADA = "OCUPADA"
LIMPIEZA_LIMPIA = "LIMPIA"
LIMPIEZA_EN_LIMPIEZA = "EN_LIMPIEZA"  # HU-39 la vuelve a LIMPIA
LIMPIEZA_FUERA_DE_SERVICIO = "FUERA_DE_SERVICIO"
ESTADOS_LIMPIEZA = (LIMPIEZA_LIMPIA, LIMPIEZA_EN_LIMPIEZA, LIMPIEZA_FUERA_DE_SERVICIO)
MENSAJE_HABITACION_NO_DISPONIBLE = "La habitación de destino no está disponible"


@dataclass(frozen=True)
class Huesped:
    id_huesped: int
    nombre: str
    id_paquete: int
    id_guia: int
    estado_cuenta: str = ESTADO_CUENTA_ABIERTA
    id_habitacion: int | None = None
    personas: int = 1  # el huésped y quienes comparten su habitación
    acompanantes: tuple[str, ...] = ()  # nombres de quienes comparten su habitación (HU-36)

    @property
    def nombres(self) -> list[str]:
        """El huésped y sus acompañantes, como los ve el guía (HU-36)."""
        return [self.nombre, *self.acompanantes]

    @property
    def cuenta_abierta(self) -> bool:
        return self.estado_cuenta == ESTADO_CUENTA_ABIERTA

    def es_del_guia(self, id_guia: int) -> bool:
        return self.id_guia == id_guia


@dataclass(frozen=True)
class CargoHuesped:
    id_cargo: int
    id_huesped: int
    concepto: str
    monto: int  # pesos colombianos, sin decimales
    moneda: str = MONEDA_CARGOS


@dataclass(frozen=True)
class Habitacion:
    """Habitación física de un alojamiento (la 101, la 204...)."""

    id_habitacion: int
    id_alojamiento: int
    numero: str
    tipo_habitacion: str  # código de TIPO_HABITACION (HU-35)
    capacidad: int
    ocupacion: str = OCUPACION_LIBRE
    limpieza: str = LIMPIEZA_LIMPIA
    fecha_actualizacion: datetime | None = None  # último cambio de limpieza (HU-39)

    @property
    def ocupada(self) -> bool:
        return self.ocupacion != OCUPACION_LIBRE

    @property
    def disponible_para_huespedes(self) -> bool:
        """HU-39: solo una habitación LIMPIA y sin huéspedes puede recibirlos."""
        return not self.ocupada and self.limpieza == LIMPIEZA_LIMPIA


def motivo_destino_no_disponible(huesped: Huesped, origen: Habitacion, destino: Habitacion) -> str | None:
    """Por qué el huésped no puede pasar a ``destino`` (None si sí puede)."""
    if destino.id_alojamiento != origen.id_alojamiento:
        detalle = "pertenece a otro alojamiento"
    elif destino.ocupacion != OCUPACION_LIBRE:
        detalle = f"está {destino.ocupacion}"
    elif destino.limpieza != LIMPIEZA_LIMPIA:
        detalle = f"está {destino.limpieza}"
    elif destino.capacidad < huesped.personas:
        detalle = f"su capacidad ({destino.capacidad}) no cubre a {huesped.personas} huéspedes"
    else:
        return None
    return f"{MENSAJE_HABITACION_NO_DISPONIBLE}: {detalle}"
