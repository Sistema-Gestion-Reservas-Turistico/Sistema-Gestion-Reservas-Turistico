from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.paquetes import obtener_caso_consultar_distintivos
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.distintivos_paquete import (
    DistintivosPaqueteDataSchema,
    DistintivosPaqueteResponseSchema,
    ErrorDistintivosPaqueteResponseSchema,
)
from app.domain.exceptions.distintivos_paquete import PersistenciaDistintivosError
from app.domain.exceptions.paquete_turistico import IdentificadorPaqueteInvalidoError
from app.domain.exceptions.recomendaciones_paquete import (
    PaquetePublicadoNoEncontradoError,
)
from app.services.use_cases.consultar_distintivos_paquete import (
    ConsultarDistintivosPaqueteUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/catalogo", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorDistintivosPaqueteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_paquete}/distintivos",
    response_model=DistintivosPaqueteResponseSchema,
    summary="Visualizar distintivos del paquete",
    description=(
        "Muestra de un vistazo las temáticas del viaje.\n\n"
        "**Entrada:** `id_paquete` (en la ruta).\n\n"
        "**Salida:** `id_paquete`, `total` y `distintivos[codigo, nombre, "
        "icono]`.\n\n"
        "Los distintivos salen de la **categoría del paquete** y de los "
        "**tipos de turismo de su destino**, sin repetirse (primero la "
        "categoría). Solo cuentan los códigos activos de la categoría de "
        "parámetros TIPO_TURISMO, de donde sale el nombre; el ícono se "
        "configura por código y, si no tiene, se usa `etiqueta`. Sin "
        "distintivos se responde 200 con lista vacía, `success: false` y "
        "`errorCode: NO_RESULTS`. Solo se consultan paquetes **PUBLICADOS**.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": DistintivosPaqueteResponseSchema,
            "description": "Distintivos del paquete (puede no tener ninguno).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_distintivos": {
                            "summary": "Aventura y Ecoturismo",
                            "value": {
                                "mensaje": "Consulta de distintivos exitosa",
                                "data": {
                                    "id_paquete": 301,
                                    "total": 2,
                                    "distintivos": [
                                        {"codigo": "AVENTURA", "nombre": "Aventura", "icono": "montana"},
                                        {"codigo": "ECOTURISMO", "nombre": "Ecoturismo", "icono": "hoja"},
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_distintivos": {
                            "summary": "Paquete sin distintivos",
                            "value": {
                                "mensaje": "El paquete no tiene distintivos asignados",
                                "data": {"id_paquete": 303, "total": 0, "distintivos": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser numérico.",
            "El identificador del paquete no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe o está en borrador.",
            "No existe un paquete publicado con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los distintivos del paquete",
        ),
    },
)
def consultar_distintivos(
    id_paquete: str = Path(
        ...,
        description="Identificador numérico del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarDistintivosPaqueteUseCase = Depends(obtener_caso_consultar_distintivos),
) -> DistintivosPaqueteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_paquete)
    except IdentificadorPaqueteInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PaquetePublicadoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaDistintivosError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return DistintivosPaqueteResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=DistintivosPaqueteDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
