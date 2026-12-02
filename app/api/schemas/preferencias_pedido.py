from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarPreferenciasRequest(BaseModel):
    """Cuerpo de PUT /api/v1/alimentacion/pedidos/{id_pedido}/preferencias.

    Reemplaza las preferencias del platillo indicado. Las listas omitidas
    se toman como vacías.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_item": 1024,
                "ingredientes_excluidos": ["Chicharrón"],
                "ingredientes_agregados": ["Aguacate"],
                "alergias": ["MANI"],
            }
        }
    )

    id_item: StrictInt | None = Field(default=None, description="Obligatorio. Platillo del pedido.")
    ingredientes_excluidos: list[str] | None = Field(default=None, description="Ingredientes del platillo.")
    ingredientes_agregados: list[str] | None = Field(default=None, description="Adicionales de la carta.")
    alergias: list[str] | None = Field(default=None, description="Opcional. Se comparan con los alérgenos del platillo.")


class PreferenciasPedidoDataSchema(BaseModel):
    id_pedido: int
    id_item: int
    ingredientes_excluidos: list[str]
    ingredientes_agregados: list[str]
    alergias: list[str]
    advertencias: list[str] = Field(description="Avisos cuando una alergia coincide con un alérgeno del platillo.")
    estado_pedido: str


class PreferenciasPedidoResponseSchema(ApiResponse[PreferenciasPedidoDataSchema]):
    pass


class ErrorPreferenciasPedidoResponseSchema(ApiErrorResponse):
    pass
