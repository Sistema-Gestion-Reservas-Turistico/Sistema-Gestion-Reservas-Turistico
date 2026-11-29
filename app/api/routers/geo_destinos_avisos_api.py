from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.destinos import obtener_caso_consultar_avisos_destino
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.avisos_destino import (
    AvisosDestinoDataSchema,
    AvisosDestinoResponseSchema,
    ErrorAvisosDestinoResponseSchema,
)
from app.domain.exceptions.avisos_destino import PersistenciaAvisosDestinoError
from app.domain.exceptions.ficha_destino import (
    DestinoActivoNoEncontradoError,
    IdentificadorDestinoInvalidoError,
)
from app.services.use_cases.consultar_avisos_destino import (
    ConsultarAvisosDestinoUseCase,
)


router = APIRouter(prefix="/api/v1/geo/destinos", tags=["Geografía"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorAvisosDestinoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_destino}/avisos",
    response_model=AvisosDestinoResponseSchema,
    summary="Consultar avisos y estado del destino",
    description=(
        "Informa restricciones y alertas vigentes para evitar contratiempos "
        "al viajar.\n\n"
        "**Entrada:** `id_destino` (en la ruta).\n\n"
        "**Salida:** `id_destino`, `estado_destino`, `total_avisos` y "
        "`avisos[id_aviso, tipo, mensaje, vigente_desde, vigente_hasta]`.\n\n"
        "**`estado_destino`** puede ser `ABIERTO`, `RESTRINGIDO` o `CERRADO` "
        "y se devuelve siempre, aunque no haya avisos.\n\n"
        "Solo se incluyen los avisos cuya vigencia incluye la fecha actual "
        "(hora de Colombia); los vencidos y los futuros no se muestran. Sin "
        "avisos vigentes se responde 200 con lista vacía, `success: false` y "
        "`errorCode: NO_RESULTS` — no es un error del servicio.\n\n"
        "**Seguridad:** requiere un JWT válido de cualquier rol."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": AvisosDestinoResponseSchema,
            "description": "Estado y avisos vigentes (puede no haber avisos).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_avisos": {
                            "summary": "Destino RESTRINGIDO con un aviso vigente",
                            "value": {
                                "mensaje": "Consulta de avisos del destino exitosa",
                                "data": {
                                    "id_destino": 15,
                                    "estado_destino": "RESTRINGIDO",
                                    "total_avisos": 1,
                                    "avisos": [
                                        {
                                            "id_aviso": 7,
                                            "tipo": "RESTRICCION",
                                            "mensaje": "Acceso limitado a 50 personas por día en el sendero principal.",
                                            "vigente_desde": "2026-10-01",
                                            "vigente_hasta": "2026-12-31",
                                        }
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_avisos": {
                            "summary": "Destino sin avisos vigentes",
                            "value": {
                                "mensaje": "El destino no tiene avisos vigentes",
                                "data": {
                                    "id_destino": 15,
                                    "estado_destino": "ABIERTO",
                                    "total_avisos": 0,
                                    "avisos": [],
                                },
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser un entero positivo.",
            "El identificador del destino no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El destino no existe o está inactivo.",
            "No existe un destino activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los avisos del destino",
        ),
    },
)
def consultar_avisos_destino(
    id_destino: str = Path(
        ...,
        description="Identificador entero positivo del destino.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarAvisosDestinoUseCase = Depends(obtener_caso_consultar_avisos_destino),
) -> AvisosDestinoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_destino)
    except IdentificadorDestinoInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except DestinoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaAvisosDestinoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return AvisosDestinoResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=AvisosDestinoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
