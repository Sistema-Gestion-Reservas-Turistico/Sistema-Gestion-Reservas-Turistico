from dataclasses import asdict

from fastapi import APIRouter, Depends, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.transporte_vehiculos import obtener_caso_registrar_vehiculo
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.vehiculo import (
    ErrorVehiculoResponseSchema,
    RegistrarVehiculoRequest,
    RegistrarVehiculoResponseSchema,
    VehiculoDataSchema,
)
from app.domain.exceptions.vehiculo import (
    DatosVehiculoInvalidosError,
    PersistenciaVehiculoError,
    PlacaDuplicadaError,
)
from app.domain.models.vehiculo import RegistrarVehiculoCreate
from app.services.use_cases.registrar_vehiculo import RegistrarVehiculoUseCase


router = APIRouter(prefix="/api/v1/transporte/vehiculos", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorVehiculoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=RegistrarVehiculoResponseSchema,
    summary="Registrar ficha técnica del vehículo",
    description=(
        "Construye el inventario de la flota que luego se asigna a paquetes y "
        "rutas (HU-25). Registra la ficha técnica en estado **ACTIVO**.\n\n"
        "**Entrada:** `placa` (formato AAA123, única), `marca`, `modelo_anio`, "
        "`capacidad` (entero > 0) y `tipo_vehiculo` (código activo de la "
        "categoría TIPO_VEHICULO).\n\n"
        "**Salida:** `id_vehiculo`, `placa`, `marca`, `modelo_anio`, "
        "`capacidad`, `tipo_vehiculo`, `estado`.\n\n"
        "**Seguridad:** requiere JWT con rol **Administrador**."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": RegistrarVehiculoResponseSchema,
            "description": "Vehículo registrado en estado ACTIVO.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Vehículo registrado exitosamente",
                        "data": {
                            "id_vehiculo": 18,
                            "placa": "ABC123",
                            "marca": "Chevrolet",
                            "modelo_anio": 2023,
                            "capacidad": 35,
                            "tipo_vehiculo": "BUS",
                            "estado": "ACTIVO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Campo faltante o inválido (placa, marca, año, capacidad o tipo).",
            "La capacidad debe ser un número entero mayor a 0",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _error_doc(
            "Se requiere rol Administrador.", "Administrator access is required"
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "La placa ya está registrada.", "La placa ya está registrada"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar el vehículo",
        ),
    },
)
def registrar_vehiculo(
    solicitud: RegistrarVehiculoRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: RegistrarVehiculoUseCase = Depends(obtener_caso_registrar_vehiculo),
) -> RegistrarVehiculoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(RegistrarVehiculoCreate(**solicitud.model_dump()))
    except DatosVehiculoInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PlacaDuplicadaError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaVehiculoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return RegistrarVehiculoResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=VehiculoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
