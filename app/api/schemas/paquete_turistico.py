from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class RecomendacionRequest(BaseModel):
    tipo: str | None = Field(default=None, description="ROPA, CALZADO o EQUIPO.")
    descripcion: str | None = Field(default=None, description="Elemento sugerido.")


class EstructurarPaqueteRequest(BaseModel):
    """Cuerpo de POST /api/v1/paquetes/admin.

    Los campos son opcionales en el esquema para que el caso de uso valide
    cada uno y responda 400 con un mensaje que indique cuál falló.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Aventura en el Eje Cafetero",
                "descripcion": "Recorrido de cuatro días por fincas cafeteras",
                "id_destino": 15,
                "categoria": "AVENTURA",
                "nivel_exigencia": "MEDIO",
                "fecha_inicio": "2027-02-05",
                "fecha_fin": "2027-02-08",
                "cupo_maximo": 30,
                "condiciones": "Edad mínima 12 años. Incluye seguro de viaje.",
            }
        }
    )

    nombre: str | None = Field(default=None, description="Nombre del paquete.")
    descripcion: str | None = Field(default=None, description="Descripción general.")
    id_destino: StrictInt | None = Field(
        default=None, description="Destino registrado y activo (NEW-01)."
    )
    categoria: str | None = Field(
        default=None, description="Valor activo de la categoría TIPO_TURISMO."
    )
    nivel_exigencia: str | None = Field(
        default=None, description="Valor activo de la categoría NIVEL_EXIGENCIA."
    )
    fecha_inicio: str | None = Field(default=None, description="Formato YYYY-MM-DD.")
    fecha_fin: str | None = Field(
        default=None, description="Formato YYYY-MM-DD; no anterior a fecha_inicio."
    )
    cupo_maximo: StrictInt | None = Field(default=None, description="Entero mayor a 0.")
    condiciones: str | None = Field(
        default=None, description="Restricciones y condiciones generales del viaje."
    )
    recomendaciones: list[RecomendacionRequest] | None = Field(
        default=None,
        description=(
            "Opcional. Ropa, calzado y equipo sugerido "
            '(p. ej. [{"tipo": "CALZADO", "descripcion": "Botas de senderismo"}]); '
            "se consultan en HU-53."
        ),
    )


class PaqueteTuristicoDataSchema(BaseModel):
    id_paquete: int
    nombre: str
    id_destino: int
    categoria: str
    nivel_exigencia: str
    fecha_inicio: str = Field(description="Formato YYYY-MM-DD.")
    fecha_fin: str = Field(description="Formato YYYY-MM-DD.")
    duracion_dias: int
    cupo_maximo: int
    estado: str


class EstructurarPaqueteResponseSchema(ApiResponse[PaqueteTuristicoDataSchema]):
    pass


class ErrorPaqueteResponseSchema(ApiErrorResponse):
    pass
