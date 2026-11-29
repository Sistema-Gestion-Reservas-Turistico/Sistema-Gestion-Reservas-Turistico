from dataclasses import dataclass, field


MENSAJE_AVISOS_EXITOSO = "Consulta de avisos del destino exitosa"
MENSAJE_SIN_AVISOS = "El destino no tiene avisos vigentes"


@dataclass(frozen=True)
class AvisoDestinoItem:
    id_aviso: int
    tipo: str
    mensaje: str
    vigente_desde: str | None  # YYYY-MM-DD
    vigente_hasta: str | None  # YYYY-MM-DD


@dataclass(frozen=True)
class AvisosDestinoData:
    id_destino: int
    estado_destino: str
    total_avisos: int
    avisos: list[AvisoDestinoItem] = field(default_factory=list)


@dataclass(frozen=True)
class AvisosDestinoResponse:
    mensaje: str
    data: AvisosDestinoData
    success: bool
