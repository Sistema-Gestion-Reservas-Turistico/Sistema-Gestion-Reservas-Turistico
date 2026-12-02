from dataclasses import dataclass


MENSAJE_AJUSTE_REGISTRADO = "Ajuste de alojamiento registrado exitosamente"


@dataclass(frozen=True)
class RegistrarAjusteCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_paquete: int | None = None
    tipo_ajuste: str | None = None
    id_alojamiento_nuevo: int | None = None
    motivo: str | None = None


@dataclass(frozen=True)
class AjusteAlojamientoData:
    id_ajuste: int
    id_paquete: int
    tipo_ajuste: str
    id_alojamiento_anterior: int
    id_alojamiento_nuevo: int | None
    estado_asignacion: str


@dataclass(frozen=True)
class AjusteAlojamientoResponse:
    mensaje: str
    data: AjusteAlojamientoData
    success: bool = True
