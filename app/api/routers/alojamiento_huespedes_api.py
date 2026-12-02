from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import ROL_GUIA, requerir_rol_jwt
from app.api.dependencies.huespedes import obtener_caso_registrar_cargo
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.cargo_huesped import (
    CargoHuespedDataSchema,
    CargoHuespedResponseSchema,
    ErrorCargoHuespedResponseSchema,
    RegistrarCargoRequest,
)
from app.domain.exceptions.cargo_huesped import (
    DatosCargoInvalidosError,
    EstadoCuentaCerradoError,
    HuespedDelGuiaNoEncontradoError,
    PersistenciaCargoError,
)
from app.domain.models.cargo_huesped import RegistrarCargoCreate
from app.services.use_cases.registrar_cargo_huesped import RegistrarCargoHuespedUseCase


router = APIRouter(prefix="/api/v1/alojamiento/huespedes", tags=["Alojamientos"])

autorizar_guia_cargos_jwt = requerir_rol_jwt(
    ROL_GUIA, "Solo un usuario con rol Guía puede registrar cargos del huésped"
)


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorCargoHuespedResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "/{id_huesped}/cargos",
    status_code=status.HTTP_201_CREATED,
    response_model=CargoHuespedResponseSchema,
    summary="Registrar cargo adicional del huésped",
    description=(
        "Lleva el control de los consumos extra de cada huésped durante la "
        "estadía.\n\n"
        "**Entrada:** `id_huesped` (ruta), `concepto` y `monto` (número "
        "mayor a 0, en pesos colombianos).\n\n"
        "**Salida:** `id_cargo`, `id_huesped`, `concepto`, `monto`, "
        "`total_cargos` (suma de todos los cargos del huésped) y `moneda`.\n\n"
        "**Reglas:** el huésped debe ser de un tour del guía autenticado "
        "(404 si no existe o es de otro guía). Si su estado de cuenta ya "
        "está cerrado, el cargo se rechaza (409).\n\n"
        "**Seguridad:** requiere JWT con rol **Guía**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": CargoHuespedResponseSchema,
            "description": "Cargo registrado con el total acumulado.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Cargo registrado exitosamente",
                        "data": {
                            "id_cargo": 5001,
                            "id_huesped": 7001,
                            "concepto": "Minibar",
                            "monto": 35000,
                            "total_cargos": 85000,
                            "moneda": "COP",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Monto o concepto inválidos.", "El monto debe ser un número mayor a 0"
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "El rol no es Guía.", "Solo un usuario con rol Guía puede registrar cargos del huésped"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El huésped no existe o no es de un tour del guía.",
            "No existe un huésped de sus tours con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "El estado de cuenta del huésped ya está cerrado.",
            "El estado de cuenta del huésped está cerrado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar el cargo del huésped",
        ),
    },
)
def registrar_cargo(
    solicitud: RegistrarCargoRequest,
    id_huesped: str = Path(
        ...,
        description="Identificador entero positivo del huésped.",
        json_schema_extra={"type": "integer"},
    ),
    id_guia: int = Depends(autorizar_guia_cargos_jwt),
    caso: RegistrarCargoHuespedUseCase = Depends(obtener_caso_registrar_cargo),
) -> CargoHuespedResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_huesped, id_guia, RegistrarCargoCreate(**solicitud.model_dump()))
    except DatosCargoInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except HuespedDelGuiaNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except EstadoCuentaCerradoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaCargoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return CargoHuespedResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=CargoHuespedDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
