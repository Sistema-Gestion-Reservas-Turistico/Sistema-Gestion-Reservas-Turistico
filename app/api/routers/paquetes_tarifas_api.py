from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.paquetes import obtener_caso_registrar_tarifas
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.tarifas_paquete import (
    ErrorTarifasPaqueteResponseSchema,
    RegistrarTarifasRequest,
    TarifasPaqueteDataSchema,
    TarifasPaqueteResponseSchema,
)
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.exceptions.tarifas_paquete import (
    DatosTarifasInvalidosError,
    PaquetePublicadoTarifasError,
    PersistenciaTarifasError,
)
from app.domain.models.tarifas_paquete import RegistrarTarifasCreate
from app.services.use_cases.registrar_tarifas_paquete import RegistrarTarifasPaqueteUseCase


router = APIRouter(prefix="/api/v1/paquetes/admin", tags=["Paquetes turísticos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorTarifasPaqueteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.put(
    "/{id_paquete}/tarifas",
    response_model=TarifasPaqueteResponseSchema,
    summary="Definir tarifas de los componentes del paquete",
    description=(
        "Registra de dónde sale el costo que consolida la publicación del "
        "paquete (HU-50).\n\n"
        "**Entrada:** `id_paquete` (ruta), `costo_transporte` y "
        "`costo_alojamiento` (obligatorios), `costo_alimentacion` (solo si el "
        "paquete tiene plan de alimentación) y `moneda` (COP).\n\n"
        "**Salida:** `id_paquete`, los tres costos, `moneda`, "
        "`subtotal_parcial` (suma sin impuestos) y `estado_tarifas`.\n\n"
        "**Reglas:** el paquete debe estar en **BORRADOR**; cada costo debe "
        "ser mayor o igual a 0 y corresponder a un componente vinculado "
        "(transporte HU-25/HU-47, alojamiento HU-48, alimentación HU-49). "
        "Registrar de nuevo reemplaza las tarifas anteriores, y HU-50 usa "
        "estas tarifas al calcular el precio.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": TarifasPaqueteResponseSchema,
            "description": "Tarifas registradas (reemplazan las anteriores).",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Tarifas del paquete registradas exitosamente",
                        "data": {
                            "id_paquete": 301,
                            "costo_transporte": 4500000,
                            "costo_alojamiento": 12000000,
                            "costo_alimentacion": 3000000,
                            "moneda": "COP",
                            "subtotal_parcial": 19500000,
                            "estado_tarifas": "COMPLETAS",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Costo faltante o negativo, moneda distinta de COP o componente no vinculado.",
            "Los costos deben ser números mayores o iguales a 0",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe.", "No existe un paquete con el identificador indicado"
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "El paquete ya está publicado.",
            "El paquete ya está publicado; no se pueden modificar sus tarifas",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar las tarifas del paquete",
        ),
    },
)
def registrar_tarifas(
    solicitud: RegistrarTarifasRequest,
    id_paquete: str = Path(
        ...,
        description="Identificador entero positivo del paquete.",
        json_schema_extra={"type": "integer"},
    ),
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarTarifasPaqueteUseCase = Depends(obtener_caso_registrar_tarifas),
) -> TarifasPaqueteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_paquete, RegistrarTarifasCreate(**solicitud.model_dump()))
    except (IdentificadorPaqueteInvalidoError, DatosTarifasInvalidosError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PaqueteNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PaquetePublicadoTarifasError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaTarifasError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return TarifasPaqueteResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=TarifasPaqueteDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
