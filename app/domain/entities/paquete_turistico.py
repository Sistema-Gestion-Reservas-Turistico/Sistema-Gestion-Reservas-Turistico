from dataclasses import dataclass
from datetime import date
from decimal import Decimal


ESTADO_BORRADOR = "BORRADOR"
ESTADO_PUBLICADO = "PUBLICADO"  # lo asigna la publicación (HU-50)


def calcular_duracion_dias(fecha_inicio: date, fecha_fin: date) -> int:
    """Días de viaje contando el día de inicio y el de fin.

    Del 2027-02-05 al 2027-02-08 son 4 días.
    """
    return (fecha_fin - fecha_inicio).days + 1


@dataclass(frozen=True)
class PaqueteTuristico:
    id_paquete: int
    nombre: str
    descripcion: str
    id_destino: int
    categoria: str
    nivel_exigencia: str
    fecha_inicio: date
    fecha_fin: date
    cupo_maximo: int
    condiciones: str
    estado: str = ESTADO_BORRADOR
    # Total con impuestos que fija la publicación (HU-50). Pendiente confirmar
    # si es el total del paquete o el precio por persona.
    precio: Decimal | int | None = None

    @property
    def duracion_dias(self) -> int:
        return calcular_duracion_dias(self.fecha_inicio, self.fecha_fin)

    @property
    def visible_para_clientes(self) -> bool:
        # Solo los paquetes publicados (HU-50) aparecen en el catálogo.
        return self.estado == ESTADO_PUBLICADO

    def tiene_mismo_nombre_y_fechas(self, otro: "PaqueteTuristico") -> bool:
        return (
            self.nombre.strip().casefold() == otro.nombre.strip().casefold()
            and self.fecha_inicio == otro.fecha_inicio
            and self.fecha_fin == otro.fecha_fin
        )
