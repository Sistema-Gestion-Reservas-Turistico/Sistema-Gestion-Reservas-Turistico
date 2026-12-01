from dataclasses import dataclass, field


MENSAJE_DESTINOS = "Consulta de destinos exitosa"
MENSAJE_SIN_DESTINOS_DEL_TIPO = "No existen destinos para el tipo de turismo indicado"
MENSAJE_SIN_DESTINOS = "No existen destinos activos"


@dataclass(frozen=True)
class DestinoListadoItem:
    id_destino: int
    nombre: str
    municipio: str
    departamento: str
    tipos_turismo: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ListadoDestinosData:
    tipo_turismo: str | None  # None cuando no se filtra
    total: int
    destinos: list[DestinoListadoItem] = field(default_factory=list)


@dataclass(frozen=True)
class ListadoDestinosResponse:
    mensaje: str
    data: ListadoDestinosData
    success: bool
