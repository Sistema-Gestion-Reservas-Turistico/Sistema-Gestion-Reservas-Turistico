from dataclasses import dataclass, field


MENSAJE_ITEM_CARTA_REGISTRADO = "Ítem de carta registrado exitosamente"


@dataclass(frozen=True)
class RegistrarItemCartaCreate:
    """Datos del cuerpo de POST /api/v1/alimentacion/menu, sin validar."""

    id_restaurante: object = None
    tipo_item: object = None
    nombre: object = None
    descripcion: object = None
    precio: object = None
    ingredientes: object = None
    ingredientes_adicionales: object = None
    contiene_alergenos: object = None
    alergenos: object = None
    etiquetas_dieta: object = None
    componentes: object = None
    imagen_url: object = None
    orden: object = None


@dataclass(frozen=True)
class ItemCartaData:
    id_item: int
    id_restaurante: int
    tipo_item: str
    nombre: str
    precio: int | float
    contiene_alergenos: bool
    alergenos: list[str] = field(default_factory=list)
    etiquetas_dieta: list[str] = field(default_factory=list)
    orden: int = 0
    estado: str = "DISPONIBLE"


@dataclass(frozen=True)
class ItemCartaResponse:
    mensaje: str
    data: ItemCartaData
    success: bool = True
