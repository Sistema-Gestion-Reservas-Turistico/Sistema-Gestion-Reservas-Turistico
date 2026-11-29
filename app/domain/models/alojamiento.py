from dataclasses import dataclass, field

from app.domain.entities.alojamiento import Alojamiento


MENSAJE_ALOJAMIENTO_REGISTRADO = "Alojamiento registrado exitosamente"
MENSAJE_ALOJAMIENTO_ACTUALIZADO = "Alojamiento actualizado exitosamente"


@dataclass(frozen=True)
class HabitacionCreate:
    tipo_habitacion: str | None = None
    cantidad: int | None = None
    capacidad_personas: int | None = None
    precio_noche: float | None = None


@dataclass(frozen=True)
class AlojamientoCreate:
    """Datos tal como llegan (crear o editar); el caso de uso los valida."""

    nombre: str | None = None
    descripcion: str | None = None
    direccion: str | None = None
    id_municipio: int | None = None
    latitud: float | None = None
    longitud: float | None = None
    servicios: list[str] | None = None
    habitaciones: list[HabitacionCreate] | None = None
    imagenes: list[str] | None = None


@dataclass(frozen=True)
class AlojamientoData:
    id_alojamiento: int
    nombre: str
    id_municipio: int
    total_habitaciones: int
    tipos_habitacion: list[str] = field(default_factory=list)
    estado: str = ""

    @classmethod
    def desde_alojamiento(cls, alojamiento: Alojamiento) -> "AlojamientoData":
        return cls(
            id_alojamiento=alojamiento.id_alojamiento,
            nombre=alojamiento.nombre,
            id_municipio=alojamiento.id_municipio,
            total_habitaciones=alojamiento.total_habitaciones,
            tipos_habitacion=alojamiento.tipos_habitacion,
            estado=alojamiento.estado,
        )


@dataclass(frozen=True)
class AlojamientoResponse:
    mensaje: str
    data: AlojamientoData
    success: bool = True
