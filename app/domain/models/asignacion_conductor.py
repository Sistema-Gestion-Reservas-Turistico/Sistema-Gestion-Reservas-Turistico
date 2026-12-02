from dataclasses import dataclass


MENSAJE_CONDUCTOR_ASIGNADO = "Conductor asignado al vehículo exitosamente"


@dataclass(frozen=True)
class AsignarConductorCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_conductor: int | None = None
    fecha_inicio: str | None = None
    fecha_fin: str | None = None


@dataclass(frozen=True)
class AsignacionConductorData:
    id_vehiculo: int
    placa: str
    id_conductor: int
    nombre_conductor: str
    fecha_inicio: str  # YYYY-MM-DD
    fecha_fin: str  # YYYY-MM-DD
    estado_asignacion: str


@dataclass(frozen=True)
class AsignacionConductorResponse:
    mensaje: str
    data: AsignacionConductorData
    success: bool = True
