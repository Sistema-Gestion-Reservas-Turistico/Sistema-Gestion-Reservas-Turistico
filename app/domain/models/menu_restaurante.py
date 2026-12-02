from dataclasses import dataclass, field


MENSAJE_CARTA = "Consulta de carta con etiquetas de dieta exitosa"
MENSAJE_SIN_ITEMS_ETIQUETA = "No existen platillos con la etiqueta indicada en el restaurante"
MENSAJE_SIN_ITEMS = "El restaurante no tiene platillos disponibles"


@dataclass(frozen=True)
class EtiquetaDieta:
    codigo: str  # de RESTRICCION_ALIMENTARIA
    nombre: str


@dataclass(frozen=True)
class ItemCarta:
    id_item: int
    nombre: str
    precio: int | float
    etiquetas_dieta: list[EtiquetaDieta] = field(default_factory=list)
    alergenos: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CartaRestauranteData:
    id_restaurante: int
    etiqueta_filtro: str | None  # None cuando no se filtra
    total_items: int
    items: list[ItemCarta] = field(default_factory=list)


@dataclass(frozen=True)
class CartaRestauranteResponse:
    mensaje: str
    data: CartaRestauranteData
    success: bool
