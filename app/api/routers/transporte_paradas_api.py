from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_guia_jwt
from app.api.dependencies.transporte_rutas import obtener_caso_consultar_paradas
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.paradas_ruta import (
    ErrorParadasRutaResponseSchema,
    ParadasRutaDataSchema,
    ParadasRutaResponseSchema,
)
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError, RutaNoEncontradaError
from app.domain.exceptions.paradas_ruta import PersistenciaParadasError
from app.services.use_cases.consultar_paradas_ruta import ConsultarParadasRutaUseCase


router = APIRouter(prefix="/api/v1/transporte/rutas", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorParadasRutaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_ruta}/paradas",
    response_model=ParadasRutaResponseSchema,
    summary="Consultar puntos de parada",
    description=(
        "Le da al guía el cronograma que debe cumplir con el grupo.\n\n"
        "**Entrada:** `id_ruta` (en la ruta).\n\n"
        "**Salida:** `id_ruta`, `total` y `paradas[orden, nombre, "
        "tipo_parada, hora_programada]`, ordenadas por `hora_programada` "
        "ascendente; las paradas sin hora van al final, en el orden del "
        "recorrido.\n\n"
        "El `tipo_parada` es el que definió NEW-03 (ORIGEN, INTERMEDIA, "
        "ATRACTIVO, DESTINO...). Sin paradas se responde 200 con lista "
        "vacía, `success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere JWT con rol **Guía**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ParadasRutaResponseSchema,
            "description": "Paradas de la ruta (puede no tener ninguna).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_paradas": {
                            "summary": "Tres paradas entre las 07:00 y las 09:00",
                            "value": {
                                "mensaje": "Consulta de paradas exitosa",
                                "data": {
                                    "id_ruta": 44,
                                    "total": 3,
                                    "paradas": [
                                        {"orden": 1, "nombre": "Terminal de Armenia", "tipo_parada": "ABORDAJE", "hora_programada": "07:00"},
                                        {"orden": 2, "nombre": "Mirador de Salento", "tipo_parada": "VISITA", "hora_programada": "08:00"},
                                        {"orden": 3, "nombre": "Reserva Natural Demo", "tipo_parada": "ACTIVIDAD", "hora_programada": "09:00"},
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_paradas": {
                            "summary": "Ruta sin paradas",
                            "value": {
                                "mensaje": "La ruta no tiene paradas programadas",
                                "data": {"id_ruta": 50, "total": 0, "paradas": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser un entero positivo.",
            "El identificador de la ruta no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "El rol no es Guía.",
            "Solo un usuario con rol Guía puede consultar las paradas de la ruta",
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La ruta no existe.", "No existe una ruta con el identificador indicado"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar las paradas de la ruta",
        ),
    },
)
def consultar_paradas(
    id_ruta: str = Path(
        ...,
        description="Identificador entero positivo de la ruta.",
        json_schema_extra={"type": "integer"},
    ),
    _: int = Depends(autorizar_guia_jwt),
    caso: ConsultarParadasRutaUseCase = Depends(obtener_caso_consultar_paradas),
) -> ParadasRutaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_ruta)
    except IdentificadorRutaInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RutaNoEncontradaError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaParadasError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ParadasRutaResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=ParadasRutaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
