from dataclasses import dataclass


MENSAJE_ALOJAMIENTO_ASIGNADO = "Alojamiento asignado al paquete exitosamente"


@dataclass(frozen=True)
class AsignarAlojamientoCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_alojamiento: int | None = None
    tipo_habitacion: str | None = None
    cantidad_habitaciones: int | None = None
    fecha_ingreso: str | None = None  # YYYY-MM-DD
    fecha_salida: str | None = None  # YYYY-MM-DD


@dataclass(frozen=True)
class AsignacionAlojamientoData:
    id_paquete: int
    id_alojamiento: int
    nombre_alojamiento: str
    tipo_habitacion: str
    cantidad_habitaciones: int
    fecha_ingreso: str
    fecha_salida: str
    noches: int
    estado_asignacion: str


@dataclass(frozen=True)
class AsignacionAlojamientoResponse:
    mensaje: str
    data: AsignacionAlojamientoData
    success: bool = True
