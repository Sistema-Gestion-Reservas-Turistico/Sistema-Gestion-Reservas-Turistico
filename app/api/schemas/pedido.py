from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class ItemPedidoRequest(BaseModel):
    id_item: StrictInt | None = Field(default=None, description="Ítem DISPONIBLE de la carta del restaurante.")
    cantidad: StrictInt | None = Field(default=None, description="Entero mayor a 0.")


class RegistrarPedidoRequest(BaseModel):
    """Cuerpo de POST /api/v1/alimentacion/pedidos.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={"example": {"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": 2}]}}
    )

    id_restaurante: StrictInt | None = Field(default=None, description="Restaurante aliado activo.")
    items: list[ItemPedidoRequest] | None = Field(default=None, description="Al menos un ítem, sin repetir.")
    id_reserva: StrictInt | None = Field(default=None, description="Opcional. Reserva del cliente (NEW-05).")


class ItemPedidoSchema(BaseModel):
    id_item: int
    nombre: str
    cantidad: int
    precio_unitario: int | float = Field(description="Precio especial vigente (HU-44) o regular.")


class PedidoDataSchema(BaseModel):
    id_pedido: int
    id_restaurante: int
    estado: str = Field(description="BORRADOR o CONFIRMADO.")
    items: list[ItemPedidoSchema]
    total: int | float = Field(description="Suma de cantidad por precio_unitario.")


class PedidoResponseSchema(ApiResponse[PedidoDataSchema]):
    pass


class ErrorPedidoResponseSchema(ApiErrorResponse):
    pass
