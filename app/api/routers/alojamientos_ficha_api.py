from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.alojamientos import obtener_caso_consultar_ficha_alojamiento
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.ficha_alojamiento import (
    ErrorFichaAlojamientoResponseSchema,
    FichaAlojamientoDataSchema,
    FichaAlojamientoResponseSchema,
)
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.exceptions.ficha_alojamiento import PersistenciaFichaAlojamientoError
from app.services.use_cases.consultar_ficha_alojamiento import ConsultarFichaAlojamientoUseCase


router = APIRouter(prefix="/api/v1/alojamiento/catalogo", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorFichaAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_alojamiento}",
    response_model=FichaAlojamientoResponseSchema,
    summary="Consultar ficha del alojamiento",
    description=(
        "Le da al cliente la información necesaria para elegir hospedaje.\n\n"
        "**Entrada:** `id_alojamiento` (ruta, numérico).\n\n"
        "**Salida:** `id_alojamiento`, `nombre`, `descripcion`, `direccion`, "
        "`municipio`, `departamento`, `servicios` (códigos), `imagenes` "
        "(URLs registradas en NEW-02) y `total_habitaciones`.\n\n"
        "Un alojamiento inactivo, o de un municipio deshabilitado, se trata "
        "como inexistente (404), igual que en el listado (HU-32). El detalle "
        "de servicios con íconos está en `/{id_alojamiento}/servicios` "
        "(HU-34) y el de habitaciones en `/{id_alojamiento}/habitaciones` "
        "(HU-35).\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": FichaAlojamientoResponseSchema,
            "description": "Ficha del alojamiento.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta de ficha del alojamiento exitosa",
                        "data": {
                            "id_alojamiento": 27,
                            "nombre": "Hotel Aliado Central",
                            "descripcion": "Hotel en el centro de Armenia con acceso a rutas de café.",
                            "direccion": "Calle 20 # 14-35",
                            "municipio": "Armenia",
                            "departamento": "Quindío",
                            "servicios": ["WIFI", "PISCINA", "DESAYUNO"],
                            "imagenes": ["https://cdn.example.com/hoteles/27/principal.jpg"],
                            "total_habitaciones": 40,
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador no es numérico.", "El identificador del alojamiento no es válido"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El alojamiento no existe o está inactivo.",
            "No existe un alojamiento activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible consultar la ficha del alojamiento"
        ),
    },
)
def consultar_ficha_alojamiento(
    id_alojamiento: str = Path(
        ...,
        description="Identificador entero positivo del alojamiento.",
        json_schema_extra={"type": "integer"},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarFichaAlojamientoUseCase = Depends(obtener_caso_consultar_ficha_alojamiento),
) -> FichaAlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_alojamiento)
    except IdentificadorAlojamientoInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except AlojamientoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaFichaAlojamientoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return FichaAlojamientoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=FichaAlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
