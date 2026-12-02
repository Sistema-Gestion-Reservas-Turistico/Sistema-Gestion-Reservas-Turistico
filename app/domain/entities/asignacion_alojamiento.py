from dataclasses import dataclass
from datetime import date, timedelta


ESTADO_ASIGNACION_ASIGNADO = "ASIGNADO"
# HU-40: tras un cambio o traslado sigue ocupando habitaciones; cancelada, no.
ESTADO_ASIGNACION_AJUSTADA = "AJUSTADA"
ESTADO_ASIGNACION_CANCELADA = "CANCELADA"
_ESTADOS_VIGENTES = (ESTADO_ASIGNACION_ASIGNADO, ESTADO_ASIGNACION_AJUSTADA)


def calcular_noches(fecha_ingreso: date, fecha_salida: date) -> int:
    """Noches de estadía: del 5 al 8 de febrero son 3 noches (5, 6 y 7)."""
    return (fecha_salida - fecha_ingreso).days


@dataclass(frozen=True)
class AsignacionAlojamiento:
    """Habitaciones de un alojamiento reservadas para un paquete (HU-48)."""

    id_asignacion: int
    id_paquete: int
    id_alojamiento: int
    tipo_habitacion: str
    cantidad_habitaciones: int
    fecha_ingreso: date
    fecha_salida: date
    estado_asignacion: str = ESTADO_ASIGNACION_ASIGNADO

    @property
    def noches(self) -> int:
        return calcular_noches(self.fecha_ingreso, self.fecha_salida)

    @property
    def vigente(self) -> bool:
        return self.estado_asignacion in _ESTADOS_VIGENTES

    def ocupa_noche(self, noche: date) -> bool:
        """True si la noche que empieza en ``noche`` está reservada.

        El día de salida queda libre: quien sale el 8 no ocupa la noche del 8.
        """
        return self.vigente and self.fecha_ingreso <= noche < self.fecha_salida


def noches_entre(fecha_ingreso: date, fecha_salida: date) -> list[date]:
    return [
        fecha_ingreso + timedelta(days=dia)
        for dia in range(calcular_noches(fecha_ingreso, fecha_salida))
    ]


def habitaciones_ocupadas(
    asignaciones: list[AsignacionAlojamiento],
    tipo_habitacion: str,
    fecha_ingreso: date,
    fecha_salida: date,
) -> int:
    """Máximo de habitaciones del tipo ocupadas en alguna noche del rango.

    Se cuenta noche por noche: dos reservas que no se cruzan entre sí no
    suman aunque ambas caigan dentro del rango pedido.
    """
    del_tipo = [a for a in asignaciones if a.tipo_habitacion == tipo_habitacion]
    return max(
        (
            sum(a.cantidad_habitaciones for a in del_tipo if a.ocupa_noche(noche))
            for noche in noches_entre(fecha_ingreso, fecha_salida)
        ),
        default=0,
    )
