from dataclasses import dataclass


MENSAJE_TRANSPORTE_VINCULADO = "Componente de transporte vinculado al paquete exitosamente"


@dataclass(frozen=True)
class VincularTransporteCreate:
    """Datos tal como llegan; el caso de uso los valida."""

    id_ruta: int | None = None
    id_vehiculo: int | None = None


@dataclass(frozen=True)
class VinculoTransporteData:
    id_paquete: int
    id_ruta: int
    id_vehiculo: int
    placa: str
    capacidad: int
    fecha_inicio: str  # YYYY-MM-DD
    fecha_fin: str  # YYYY-MM-DD
    estado_vinculo: str


@dataclass(frozen=True)
class VinculoTransporteResponse:
    mensaje: str
    data: VinculoTransporteData
    success: bool = True
