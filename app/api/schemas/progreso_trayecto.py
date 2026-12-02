from pydantic import BaseModel, Field

from app.api.responses import ApiErrorResponse, ApiResponse


class ProgresoTrayectoDataSchema(BaseModel):
    id_ruta: int
    fecha: str = Field(description="YYYY-MM-DD.")
    hora_inicio: str = Field(description="HH:MM, hora programada de salida.")
    hora_fin: str = Field(description="HH:MM, llegada estimada.")
    hora_consulta: str = Field(description="HH:MM, hora actual en Colombia.")
    porcentaje_avance: float = Field(description="Entre 0 y 100, con un decimal.")
    paradas_completadas: int
    total_paradas: int
    estado_viaje: str = Field(description="PROGRAMADO, EN_CURSO o FINALIZADO.")


class ProgresoTrayectoResponseSchema(ApiResponse[ProgresoTrayectoDataSchema]):
    pass


class ErrorProgresoTrayectoResponseSchema(ApiErrorResponse):
    pass
