from dataclasses import dataclass, field


MENSAJE_HABITACIONES_TOUR = "Consulta de habitaciones del tour exitosa"
MENSAJE_TOUR_SIN_HABITACIONES = "El tour no tiene habitaciones asignadas"


@dataclass(frozen=True)
class HabitacionTourData:
    numero: str
    tipo_habitacion: str
    estado_ocupacion: str  # LIBRE | OCUPADA
    estado_limpieza: str  # LIMPIA | EN_LIMPIEZA | FUERA_DE_SERVICIO
    huespedes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class HabitacionesTourData:
    id_tour: int
    id_alojamiento: int
    total: int
    habitaciones: list[HabitacionTourData]


@dataclass(frozen=True)
class HabitacionesTourResponse:
    mensaje: str
    data: HabitacionesTourData
    success: bool = True
