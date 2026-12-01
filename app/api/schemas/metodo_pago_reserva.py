from pydantic import BaseModel, ConfigDict, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class SeleccionarMetodoPagoRequest(BaseModel):
    """Cuerpo de PUT /api/v1/reservas/{id_reserva}/metodo-pago.

    ``metodo_pago`` es opcional en el esquema para que el caso de uso
    responda 400 con "Debe indicar el método de pago" cuando falta.
    """

    model_config = ConfigDict(json_schema_extra={"example": {"metodo_pago": "PSE"}})

    metodo_pago: str | None = Field(
        default=None,
        description="Obligatorio. Código activo de la categoría METODO_PAGO (HU-03).",
    )


class MetodoPagoReservaDataSchema(BaseModel):
    id_reserva: int
    metodo_pago: str = Field(description="Código registrado en METODO_PAGO.")
    nombre: str = Field(description="Nombre del método en parámetros.")
    estado_reserva: str


class MetodoPagoReservaResponseSchema(ApiResponse[MetodoPagoReservaDataSchema]):
    pass


class ErrorMetodoPagoReservaResponseSchema(ApiErrorResponse):
    pass
