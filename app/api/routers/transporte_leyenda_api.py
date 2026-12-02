from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.transporte_rutas import obtener_caso_consultar_leyenda
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.leyenda_ruta import (
    ErrorLeyendaRutaResponseSchema,
    LeyendaRutaDataSchema,
    LeyendaRutaResponseSchema,
)
from app.domain.exceptions.leyenda_ruta import PersistenciaLeyendaError
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError, RutaNoEncontradaError
from app.services.use_cases.consultar_leyenda_ruta import ConsultarLeyendaRutaUseCase


router = APIRouter(prefix="/api/v1/transporte/rutas", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorLeyendaRutaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_ruta}/leyenda",
    response_model=LeyendaRutaResponseSchema,
    summary="Identificar tipo de parada",
    description=(
        "Permite pintar en el mapa un ícono distinto por cada tipo de parada.\n\n"
        "**Entrada:** `id_ruta` (en la ruta).\n\n"
        "**Salida:** `id_ruta`, `leyenda[tipo_parada, nombre, icono]` (solo "
        "los tipos presentes en la ruta, sin repetir, en el orden en que "
        "aparecen) y `paradas[orden, nombre, tipo_parada, icono]` (en el "
        "orden del recorrido).\n\n"
        "El nombre de cada tipo sale de la categoría de parámetros "
        "TIPO_PARADA (HU-02) y el ícono se configura por código; un tipo sin "
        "ícono usa `punto`. Una ruta sin paradas responde 200 con listas "
        "vacías, `success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": LeyendaRutaResponseSchema,
            "description": "Leyenda y paradas de la ruta.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta de leyenda de paradas exitosa",
                        "data": {
                            "id_ruta": 44,
                            "leyenda": [
                                {"tipo_parada": "ABORDAJE", "nombre": "Abordaje", "icono": "bus"},
                                {"tipo_parada": "VISITA", "nombre": "Visita", "icono": "camara"},
                            ],
                            "paradas": [
                                {"orden": 1, "nombre": "Terminal de Armenia", "tipo_parada": "ABORDAJE", "icono": "bus"},
                                {"orden": 2, "nombre": "Mirador de Salento", "tipo_parada": "VISITA", "icono": "camara"},
                            ],
                        },
                        "success": True,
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
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La ruta no existe.", "No existe una ruta con el identificador indicado"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar la leyenda de la ruta",
        ),
    },
)
def consultar_leyenda(
    id_ruta: str = Path(
        ...,
        description="Identificador entero positivo de la ruta.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarLeyendaRutaUseCase = Depends(obtener_caso_consultar_leyenda),
) -> LeyendaRutaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_ruta)
    except IdentificadorRutaInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RutaNoEncontradaError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaLeyendaError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return LeyendaRutaResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=LeyendaRutaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
