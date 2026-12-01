from dataclasses import dataclass, field


MENSAJE_RESTRICCIONES = "Consulta de restricciones exitosa"
MENSAJE_SIN_RESTRICCIONES = "La categoría no tiene restricciones registradas"


@dataclass(frozen=True)
class RestriccionesCategoriaData:
    categoria: str
    edad_minima: int | None
    edad_maxima_sugerida: int | None
    restricciones: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RestriccionesCategoriaResponse:
    mensaje: str
    data: RestriccionesCategoriaData
    success: bool
