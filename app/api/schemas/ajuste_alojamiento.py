from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class RegistrarAjusteRequest(BaseModel):
    """Cuerpo de POST /api/v1/alojamiento/admin/ajustes.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_paquete": 301,
                "tipo_ajuste": "CAMBIO",
                "id_alojamiento_nuevo": 31,
                "motivo": "Overbooking del hotel",
            }
        }
    )

    id_paquete: StrictInt | None = Field(default=None, description="Obligatorio.")
    tipo_ajuste: str | None = Field(default=None, description="Obligatorio: CAMBIO, TRASLADO o CANCELACION.")
    id_alojamiento_nuevo: StrictInt | None = Field(
        default=None, description="Obligatorio salvo en CANCELACION."
    )
    motivo: str | None = Field(default=None, description="Obligatorio. Queda registrado para trazabilidad.")


class AjusteAlojamientoDataSchema(BaseModel):
    id_ajuste: int
    id_paquete: int
    tipo_ajuste: str
    id_alojamiento_anterior: int
    id_alojamiento_nuevo: int | None = Field(description="null en una cancelación.")
    estado_asignacion: str = Field(description="AJUSTADA (cambio o traslado) o CANCELADA.")


class AjusteAlojamientoResponseSchema(ApiResponse[AjusteAlojamientoDataSchema]):
    pass


class ErrorAjusteAlojamientoResponseSchema(ApiErrorResponse):
    pass
