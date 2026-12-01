from dataclasses import dataclass, field


MENSAJE_RECOMENDACIONES = "Consulta de recomendaciones exitosa"
MENSAJE_SIN_RECOMENDACIONES = "El paquete no tiene recomendaciones registradas"


@dataclass(frozen=True)
class RecomendacionItem:
    tipo: str
    descripcion: str


@dataclass(frozen=True)
class RecomendacionesPaqueteData:
    id_paquete: int
    total: int
    recomendaciones: list[RecomendacionItem] = field(default_factory=list)


@dataclass(frozen=True)
class RecomendacionesPaqueteResponse:
    mensaje: str
    data: RecomendacionesPaqueteData
    success: bool
