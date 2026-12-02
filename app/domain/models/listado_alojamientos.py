from dataclasses import dataclass, field


MENSAJE_ALOJAMIENTOS = "Consulta de alojamientos exitosa"
MENSAJE_SIN_ALOJAMIENTOS = "No existen alojamientos disponibles para los criterios indicados"
PAGINA_POR_DEFECTO = 1
TAMANO_POR_DEFECTO = 10


@dataclass(frozen=True)
class AlojamientoTarjeta:
    id_alojamiento: int
    nombre: str
    municipio: str
    precio_desde: int | float  # menor precio_noche de sus tipos de habitación
    imagen_url: str | None  # primera foto registrada (TEC-09)


@dataclass(frozen=True)
class ListadoAlojamientosData:
    id_municipio: int | None  # None cuando no se filtra
    pagina: int
    total: int  # alojamientos que cumplen el filtro (todas las páginas)
    alojamientos: list[AlojamientoTarjeta] = field(default_factory=list)


@dataclass(frozen=True)
class ListadoAlojamientosResponse:
    mensaje: str
    data: ListadoAlojamientosData
    success: bool
