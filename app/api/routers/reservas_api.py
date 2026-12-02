from dataclasses import asdict

from fastapi import APIRouter, Depends, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.reservas import obtener_caso_crear_reserva
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.reserva import (
    CrearReservaRequest,
    ErrorReservaResponseSchema,
    ReservaCreadaDataSchema,
    ReservaCreadaResponseSchema,
)
from app.domain.exceptions.reserva import (
    CuposInsuficientesError,
    DatosReservaInvalidosError,
    PaqueteIniciadoError,
    PaquetePublicadoNoEncontradoError,
    PersistenciaReservaError,
)
from app.domain.models.reserva import CrearReservaCreate
from app.services.use_cases.crear_reserva import CrearReservaUseCase


router = APIRouter(prefix="/api/v1/reservas", tags=["Reservas"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorReservaResponseSchema,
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
    response_model=ReservaCreadaResponseSchema,
    summary="Reservar paquete turístico",
    description=(
        "Convierte el interés del cliente en una compra concreta que pueda "
        "pagarse (HU-57, HU-58).\n\n"
        "**Entrada:** `id_paquete`, `num_viajeros` y "
        "`pasajeros[documento, nombre, fecha_nacimiento]`, uno por viajero.\n\n"
        "**Salida:** `id_reserva`, `id_paquete`, `nombre_paquete`, "
        "`num_viajeros`, `fecha_inicio`, `fecha_fin`, `estado` y "
        "`cupo_retenido_hasta`.\n\n"
        "**Reglas:** el paquete debe estar PUBLICADO (404) y no haber "
        "iniciado. Cada pasajero debe cumplir la edad mínima de la categoría "
        "del paquete (HU-55) a la fecha de inicio del viaje. Si los cupos "
        "libres no alcanzan, responde 409. La reserva queda en "
        "**PENDIENTE_PAGO** y retiene los cupos 30 minutos "
        "(`cupo_retenido_hasta`); si no se paga a tiempo, se liberan.\n\n"
        "**Seguridad:** requiere un JWT válido; la reserva queda a nombre del "
        "usuario autenticado."
    ),
    responses={
        status.HTTP_201_CREATED: {
            "model": ReservaCreadaResponseSchema,
            "description": "Reserva creada con el cupo retenido.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Reserva creada exitosamente. Cupo retenido mientras se completa el pago",
                        "data": {
                            "id_reserva": 9001,
                            "id_paquete": 301,
                            "nombre_paquete": "Aventura en el Eje Cafetero",
                            "num_viajeros": 2,
                            "fecha_inicio": "2027-02-05",
                            "fecha_fin": "2027-02-08",
                            "estado": "PENDIENTE_PAGO",
                            "cupo_retenido_hasta": "2026-10-25T21:30:00-05:00",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Pasajeros incompletos o inválidos, o un pasajero sin la edad mínima.",
            "Debe registrar los datos de cada pasajero",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El paquete no existe o no está publicado.",
            "No existe un paquete publicado con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _error_doc(
            "No hay cupos suficientes o el paquete ya inició.",
            "El paquete no tiene cupos suficientes para el número de viajeros",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.", "No fue posible crear la reserva"
        ),
    },
)
def crear_reserva(
    solicitud: CrearReservaRequest,
    claims: dict = Depends(autenticar_jwt),
    caso: CrearReservaUseCase = Depends(obtener_caso_crear_reserva),
) -> ReservaCreadaResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(int(claims["sub"]), CrearReservaCreate(**solicitud.model_dump()))
    except DatosReservaInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PaquetePublicadoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except (CuposInsuficientesError, PaqueteIniciadoError) as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaReservaError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ReservaCreadaResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=ReservaCreadaDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
