from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr

from app.api.responses import ApiErrorResponse, ApiResponse


class EtiquetaDietaSchema(BaseModel):
    codigo: str = Field(description="Código de la categoría RESTRICCION_ALIMENTARIA.")
    nombre: str


class ItemCartaSchema(BaseModel):
    id_item: int
    nombre: str
    precio: int | float
    etiquetas_dieta: list[EtiquetaDietaSchema]
    alergenos: list[str]


class CartaRestauranteDataSchema(BaseModel):
    id_restaurante: int
    etiqueta_filtro: str | None = Field(description="Etiqueta filtrada; null si no se filtró.")
    total_items: int
    items: list[ItemCartaSchema]


class CartaRestauranteResponseSchema(ApiResponse[CartaRestauranteDataSchema]):
    pass


class ErrorCartaRestauranteResponseSchema(ApiErrorResponse):
    pass


# ── HU-41: registro de ítems en la carta ────────────────────────────────


class RegistrarItemCartaRequest(BaseModel):
    """Cuerpo de POST /api/v1/alimentacion/menu.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falta.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_restaurante": 12,
                "tipo_item": "PLATILLO",
                "nombre": "Bandeja paisa",
                "descripcion": "Frijoles, arroz, carne molida, chicharrón, huevo y arepa",
                "precio": 32000,
                "ingredientes": ["Frijoles", "Arroz", "Chicharrón", "Huevo"],
                "ingredientes_adicionales": ["Aguacate"],
                "contiene_alergenos": True,
                "alergenos": ["LACTEOS"],
                "etiquetas_dieta": [],
                "componentes": [],
                "imagen_url": "https://imagenes.example.com/carta/bandeja-paisa.jpg",
                "orden": 3,
            }
        }
    )

    id_restaurante: StrictInt | None = Field(default=None, description="Obligatorio. Restaurante aliado activo.")
    tipo_item: StrictStr | None = Field(default=None, description="Obligatorio. PLATILLO, BEBIDA o COMBO.")
    nombre: StrictStr | None = Field(default=None, description="Obligatorio. Único por tipo en el restaurante.")
    descripcion: StrictStr | None = Field(default=None, description="Opcional.")
    precio: StrictInt | StrictFloat | None = Field(default=None, description="Obligatorio. Mayor a 0.")
    ingredientes: list[StrictStr] | None = Field(default=None, description="Opcional. Los puede excluir el cliente (HU-42).")
    ingredientes_adicionales: list[StrictStr] | None = Field(
        default=None, description="Opcional. Los puede agregar el cliente (HU-42)."
    )
    contiene_alergenos: StrictBool | None = Field(
        default=None, description="Obligatorio. Si es true, alergenos debe traer al menos un valor."
    )
    alergenos: list[StrictStr] | None = Field(default=None, description="Códigos como MANI, LACTEOS o MARISCOS.")
    etiquetas_dieta: list[StrictStr] | None = Field(
        default=None, description="Opcional. Códigos de RESTRICCION_ALIMENTARIA (HU-04)."
    )
    componentes: list[StrictInt] | None = Field(
        default=None, description="Solo COMBO: al menos dos id_item del mismo restaurante."
    )
    imagen_url: StrictStr | None = Field(default=None, description="Opcional. URL http(s) de la imagen ya cargada.")
    orden: StrictInt | None = Field(default=None, description="Opcional. Posición en la carta (1 = primero); sin él, al final.")


class ItemCartaDataSchema(BaseModel):
    id_item: int
    id_restaurante: int
    tipo_item: str
    nombre: str
    precio: int | float
    contiene_alergenos: bool
    alergenos: list[str]
    etiquetas_dieta: list[str] = Field(description="Códigos de RESTRICCION_ALIMENTARIA.")
    orden: int = Field(description="Posición final del ítem en la carta.")
    estado: str = Field(description="DISPONIBLE al registrarse.")


class ItemCartaResponseSchema(ApiResponse[ItemCartaDataSchema]):
    pass


class ErrorItemCartaResponseSchema(ApiErrorResponse):
    pass


# ── HU-45: disponibilidad de ítems ──────────────────────────────────────


class ActualizarDisponibilidadItemRequest(BaseModel):
    """Cuerpo de PATCH /api/v1/alimentacion/menu/{id_item}/disponibilidad."""

    model_config = ConfigDict(json_schema_extra={"example": {"disponible": False, "motivo": "Insumo agotado"}})

    disponible: StrictBool | None = Field(
        default=None, description="Obligatorio. false pausa el ítem (PAUSADO); true lo reactiva (DISPONIBLE)."
    )
    motivo: StrictStr | None = Field(default=None, description="Opcional. Máximo 200 caracteres.")


class DisponibilidadItemDataSchema(BaseModel):
    id_item: int
    nombre: str
    disponible: bool
    estado: str = Field(description="DISPONIBLE o PAUSADO.")
    motivo: str | None = Field(description="Motivo del último cambio; null si no se indicó.")
    fecha_actualizacion: str = Field(description="ISO 8601, hora de Colombia.")


class DisponibilidadItemResponseSchema(ApiResponse[DisponibilidadItemDataSchema]):
    pass


class ErrorDisponibilidadItemResponseSchema(ApiErrorResponse):
    pass
