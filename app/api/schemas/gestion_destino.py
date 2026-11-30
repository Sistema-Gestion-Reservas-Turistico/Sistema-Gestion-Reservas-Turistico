from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.api.responses import ApiErrorResponse, ApiResponse


class AvisoDestinoRequest(BaseModel):
    tipo: str | None = Field(default=None, description="Por ejemplo RESTRICCION o ALERTA.")
    mensaje: str | None = Field(default=None, description="Texto que verá el cliente (HU-19).")
    vigente_desde: str | None = Field(
        default=None, description="YYYY-MM-DD. Opcional: sin fecha rige desde siempre."
    )
    vigente_hasta: str | None = Field(
        default=None,
        description="YYYY-MM-DD. Opcional; no puede ser anterior a vigente_desde.",
    )


class DestinoRequest(BaseModel):
    """Cuerpo de POST /api/v1/geo/destinos y de PUT /{id_destino}.

    Los campos son opcionales en el esquema para que el caso de uso valide
    cada uno y responda 400 con un mensaje que nombre la regla incumplida.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nombre": "Cascada Escondida",
                "descripcion": "Cascada de 40 metros rodeada de bosque de niebla.",
                "id_municipio": 63690,
                "tipos_turismo": ["AVENTURA", "ECOTURISMO"],
                "actividades": ["Senderismo", "Observación de aves"],
                "imagen_principal_url": "https://almacenamiento.ejemplo.com/destinos/cascada.jpg",
                "estado_destino": "RESTRINGIDO",
                "avisos": [
                    {
                        "tipo": "RESTRICCION",
                        "mensaje": "Acceso limitado a 30 personas por día.",
                        "vigente_desde": "2026-12-01",
                        "vigente_hasta": "2027-01-31",
                    }
                ],
            }
        }
    )

    nombre: str | None = Field(default=None, description="Obligatorio. Único por municipio.")
    descripcion: str | None = Field(default=None, description="Descripción del destino.")
    id_municipio: StrictInt | None = Field(
        default=None, description="Obligatorio. Municipio existente y habilitado (HU-14)."
    )
    tipos_turismo: list[str] | None = Field(
        default=None,
        description="Obligatorio. Códigos activos de la categoría TIPO_TURISMO.",
    )
    actividades: list[str] | None = Field(default=None, description="Nombres de las actividades.")
    imagen_principal_url: str | None = Field(
        default=None, description="URL de la imagen ya almacenada (TEC-09)."
    )
    estado_destino: str | None = Field(
        default=None, description="ABIERTO (por defecto), RESTRINGIDO o CERRADO."
    )
    avisos: list[AvisoDestinoRequest] | None = Field(
        default=None, description="Restricciones y alertas con vigencia (las consulta HU-19)."
    )


class DestinoGestionDataSchema(BaseModel):
    id_destino: int
    nombre: str
    id_municipio: int
    tipos_turismo: list[str]
    estado_destino: str
    estado_coordenadas: str = Field(description="PENDIENTES hasta registrarlas en HU-12.")
    estado: str = Field(description="ACTIVO o INACTIVO.")


class DestinoGestionResponseSchema(ApiResponse[DestinoGestionDataSchema]):
    pass


class ErrorDestinoGestionResponseSchema(ApiErrorResponse):
    pass
