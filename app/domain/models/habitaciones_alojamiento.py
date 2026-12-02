from dataclasses import dataclass, field


MENSAJE_HABITACIONES = "Consulta de habitaciones exitosa"
MENSAJE_SIN_HABITACIONES_PARA_GRUPO = (
    "No existen habitaciones para el número de personas indicado"
)
MENSAJE_SIN_HABITACIONES = "El alojamiento no tiene habitaciones registradas"


@dataclass(frozen=True)
class HabitacionCatalogoItem:
    tipo_habitacion: str  # código de TIPO_HABITACION
    nombre: str
    capacidad_personas: int
    disponibles: int  # libres esta noche (API_INT_DispoHotel)
    precio_noche: int | float


@dataclass(frozen=True)
class HabitacionesAlojamientoData:
    id_alojamiento: int
    personas: int | None  # None cuando no se filtra
    total: int
    habitaciones: list[HabitacionCatalogoItem] = field(default_factory=list)


@dataclass(frozen=True)
class HabitacionesAlojamientoResponse:
    mensaje: str
    data: HabitacionesAlojamientoData
    success: bool
