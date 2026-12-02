from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class ItemPrecioEspecialRequest(BaseModel):
    id_item: StrictInt | None = Field(default=None, description="Ítem de la carta del restaurante.")
    precio_especial: StrictInt | StrictFloat | None = Field(default=None, description="Mayor a 0, en COP.")


class ProgramarMenuEspecialRequest(BaseModel):
    """Cuerpo de POST /api/v1/alimentacion/menu/especiales.

    Los campos son opcionales en el esquema para que el caso de uso responda
    400 con un mensaje que diga cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id_restaurante": 12,
                "nombre": "Menú de temporada alta",
                "fecha_inicio": "2026-12-15",
                "fecha_fin": "2027-01-10",
                "items": [
                    {"id_item": 1024, "precio_especial": 28000},
                    {"id_item": 1031, "precio_especial": 15000},
                ],
            }
        }
    )

    id_restaurante: StrictInt | None = Field(default=None, description="Restaurante aliado activo.")
    nombre: str | None = Field(default=None, description="Obligatorio. Máximo 100 caracteres.")
    fecha_inicio: str | None = Field(default=None, description="YYYY-MM-DD; no anterior a hoy.")
    fecha_fin: str | None = Field(default=None, description="YYYY-MM-DD; no anterior a fecha_inicio.")
    items: list[ItemPrecioEspecialRequest] | None = Field(
        default=None, description="Al menos un ítem, sin repetir, con su precio especial."
    )


class MenuEspecialDataSchema(BaseModel):
    id_menu_especial: int
    id_restaurante: int
    nombre: str
    fecha_inicio: str
    fecha_fin: str
    total_items: int
    estado: str = Field(description="PROGRAMADO, VIGENTE o VENCIDO.")


class MenuEspecialResponseSchema(ApiResponse[MenuEspecialDataSchema]):
    pass


class ErrorMenuEspecialResponseSchema(ApiErrorResponse):
    pass
