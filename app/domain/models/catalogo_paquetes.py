from dataclasses import dataclass, field


MENSAJE_CATALOGO_EXITOSO = "Consulta del catálogo de paquetes exitosa"
MENSAJE_SIN_PAQUETES_CATEGORIA = "No existen paquetes publicados para la categoría indicada"
MENSAJE_SIN_PAQUETES = "No existen paquetes publicados"
# HU-52: filtro por nivel de exigencia física.
MENSAJE_CATALOGO_EXIGENCIA = "Consulta del catálogo por exigencia física exitosa"
MENSAJE_SIN_PAQUETES_EXIGENCIA = (
    "No existen paquetes publicados para el nivel de exigencia indicado"
)
MENSAJE_SIN_PAQUETES_CATEGORIA_Y_EXIGENCIA = (
    "No existen paquetes publicados para la categoría y el nivel de exigencia indicados"
)


@dataclass(frozen=True)
class PaqueteCatalogoItem:
    id_paquete: int
    nombre: str
    categoria: str
    nivel_exigencia: str
    destino: str
    duracion_dias: int
    fecha_inicio: str  # YYYY-MM-DD
    precio: int | float | None


@dataclass(frozen=True)
class CatalogoPaquetesData:
    categoria: str | None  # None cuando no se filtra
    total: int
    paquetes: list[PaqueteCatalogoItem] = field(default_factory=list)
    nivel_exigencia: str | None = None  # HU-52; None cuando no se filtra


@dataclass(frozen=True)
class CatalogoPaquetesResponse:
    mensaje: str
    data: CatalogoPaquetesData
    success: bool
