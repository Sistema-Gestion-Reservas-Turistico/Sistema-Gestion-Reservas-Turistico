from dataclasses import asdict

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.destinos import obtener_caso_consultar_destinos_por_tipo
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.listado_destinos import (
    ErrorListadoDestinosResponseSchema,
    ListadoDestinosDataSchema,
    ListadoDestinosResponseSchema,
)
from app.domain.exceptions.listado_destinos import (
    PersistenciaListadoDestinosError,
    TipoTurismoNoExisteError,
)
from app.services.use_cases.consultar_destinos_por_tipo import (
    ConsultarDestinosPorTipoUseCase,
)


router = APIRouter(prefix="/api/v1/geo/destinos", tags=["Geografía"])

_DESTINO_EJEMPLO = {
    "id_destino": 15,
    "nombre": "Reserva Natural Demo",
    "municipio": "Salento",
    "departamento": "Quindío",
    "tipos_turismo": ["AVENTURA", "ECOTURISMO"],
}


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorListadoDestinosResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "",
    response_model=ListadoDestinosResponseSchema,
    summary="Listar destinos por tipo de turismo",
    description=(
        "Muestra solo los destinos que coinciden con el interés de viaje del "
        "cliente.\n\n"
        "**Entrada (query):** `tipo_turismo` (opcional; código de la "
        "categoría TIPO_TURISMO, p. ej. AVENTURA).\n\n"
        "**Salida:** `tipo_turismo`, `total` y `destinos[id_destino, nombre, "
        "municipio, departamento, tipos_turismo]`.\n\n"
        "Con `tipo_turismo` se valida que sea un valor activo del catálogo y "
        "se devuelven los destinos **activos** que lo tienen; sin él, todos "
        "los destinos activos. Ordenados por nombre. Si ninguno coincide se "
        "responde 200 con lista vacía, `success: false` y `errorCode: "
        "NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ListadoDestinosResponseSchema,
            "description": "Destinos encontrados (puede no haber ninguno).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_resultados": {
                            "summary": "Destinos de AVENTURA",
                            "value": {
                                "mensaje": "Consulta de destinos exitosa",
                                "data": {
                                    "tipo_turismo": "AVENTURA",
                                    "total": 1,
                                    "destinos": [_DESTINO_EJEMPLO],
                                },
                                "success": True,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Ningún destino del tipo",
                            "value": {
                                "mensaje": "No existen destinos para el tipo de turismo indicado",
                                "data": {"tipo_turismo": "AVENTURA", "total": 0, "destinos": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El tipo de turismo no es un valor activo de TIPO_TURISMO.",
            "El tipo de turismo indicado no existe en el catálogo de parámetros",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los destinos",
        ),
    },
)
def listar_destinos(
    tipo_turismo: str | None = Query(
        None,
        description="Código de la categoría TIPO_TURISMO (por ejemplo AVENTURA).",
        examples=["AVENTURA"],
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarDestinosPorTipoUseCase = Depends(
        obtener_caso_consultar_destinos_por_tipo
    ),
) -> ListadoDestinosResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(tipo_turismo)
    except TipoTurismoNoExisteError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PersistenciaListadoDestinosError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ListadoDestinosResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=ListadoDestinosDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
