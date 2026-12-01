from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.reservas import obtener_caso_seleccionar_metodo_pago
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.metodo_pago_reserva import (
    ErrorMetodoPagoReservaResponseSchema,
    MetodoPagoReservaDataSchema,
    MetodoPagoReservaResponseSchema,
    SeleccionarMetodoPagoRequest,
)
from app.domain.exceptions.reserva import (
    DatosMetodoPagoInvalidosError,
    MetodoPagoNoDisponibleError,
    PersistenciaMetodoPagoError,
    ReservaNoEditableError,
    ReservaNoEncontradaError,
)
from app.domain.models.metodo_pago_reserva import SeleccionarMetodoPagoCreate
from app.services.use_cases.seleccionar_metodo_pago import SeleccionarMetodoPagoUseCase


router = APIRouter(prefix="/api/v1/reservas", tags=["Reservas"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorMetodoPagoReservaResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.put(
    "/{id_reserva}/metodo-pago",
    response_model=MetodoPagoReservaResponseSchema,
    summary="Seleccionar método de pago",
    description=(
        "Deja definido con qué método se cobrará la reserva; es el que usa "
        "HU-58 para armar la solicitud a la pasarela.\n\n"
        "**Entrada:** `id_reserva` (ruta) y `metodo_pago` (código activo de "
        "la categoría METODO_PAGO, HU-03).\n\n"
        "**Salida:** `id_reserva`, `metodo_pago`, `nombre` (del método en "
        "parámetros) y `estado_reserva`.\n\n"
        "**Reglas:** la reserva debe ser del cliente autenticado y estar "
        "**PENDIENTE_PAGO**; mientras lo esté, el método puede cambiarse las "
        "veces que se quiera. Una reserva de otro cliente responde 404, igual "
        "que una inexistente.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": MetodoPagoReservaResponseSchema,
            "description": "Método guardado en la reserva.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Método de pago seleccionado exitosamente",
                        "data": {
                            "id_reserva": 9001,
                            "metodo_pago": "PSE",
                            "nombre": "PSE",
                            "estado_reserva": "PENDIENTE_PAGO",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Método inactivo o inexistente, faltante o identificador inválido.",
            "El método de pago seleccionado no está disponible",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La reserva no existe o no es del cliente autenticado.",
            "No existe una reserva con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "La reserva ya fue pagada o cancelada.",
            "La reserva ya no admite cambios en el método de pago",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible registrar el método de pago",
        ),
    },
)
def seleccionar_metodo_pago(
    solicitud: SeleccionarMetodoPagoRequest,
    id_reserva: str = Path(
        ...,
        description="Identificador entero positivo de la reserva.",
        json_schema_extra={"type": "integer"},
    ),
    claims: dict = Depends(autenticar_jwt),
    caso: SeleccionarMetodoPagoUseCase = Depends(obtener_caso_seleccionar_metodo_pago),
) -> MetodoPagoReservaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(
            id_reserva,
            int(claims["sub"]),
            SeleccionarMetodoPagoCreate(metodo_pago=solicitud.metodo_pago),
        )
    except (DatosMetodoPagoInvalidosError, MetodoPagoNoDisponibleError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except ReservaNoEncontradaError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except ReservaNoEditableError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaMetodoPagoError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return MetodoPagoReservaResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=MetodoPagoReservaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
