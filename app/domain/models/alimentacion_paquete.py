from dataclasses import dataclass


MENSAJE_PLAN_ASOCIADO = "Plan de alimentación asociado al paquete exitosamente"


@dataclass(frozen=True)
class AsociarAlimentacionCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_restaurante: int | None = None
    tipo_alimentacion: str | None = None
    dias: int | None = None


@dataclass(frozen=True)
class AlimentacionPaqueteData:
    id_paquete: int
    id_restaurante: int
    nombre_restaurante: str
    tipo_alimentacion: str
    dias: int
    estado_asignacion: str


@dataclass(frozen=True)
class AlimentacionPaqueteResponse:
    mensaje: str
    data: AlimentacionPaqueteData
    success: bool = True
