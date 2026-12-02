from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, status

from app.api.dependencies.abordaje import obtener_caso_consultar_abordaje
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.punto_abordaje import (
    ErrorPuntoAbordajeResponseSchema,
    PuntoAbordajeDataSchema,
    PuntoAbordajeResponseSchema,
)
from app.domain.exceptions.punto_abordaje import (
    IdentificadorReservaInvalidoError,
    PersistenciaAbordajeError,
    ProveedorMapaAbordajeError,
    PuntoAbordajeNoDefinidoError,
    ReservaCanceladaAbordajeError,
    ReservaClienteNoEncontradaError,
)
from app.services.use_cases.consultar_punto_abordaje import ConsultarPuntoAbordajeUseCase


router = APIRouter(prefix="/api/v1/transporte/reservas", tags=["Transporte"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorPuntoAbordajeResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_reserva}/abordaje",
    response_model=PuntoAbordajeResponseSchema,
    summary="Consultar punto de abordaje",
    description=(
        "Le indica al cliente dónde y a qué hora debe presentarse.\n\n"
        "**Entrada:** `id_reserva` (en la ruta).\n\n"
        "**Salida:** `id_reserva`, `nombre_punto`, `latitud`, `longitud`, "
        "`fecha_abordaje`, `hora_abordaje` y `url_mapa`.\n\n"
        "El punto es la parada marcada con `es_punto_abordaje` (NEW-03) en "
        "la ruta vinculada al paquete de la reserva (HU-25/HU-47); la hora es "
        "su `hora_programada` y la fecha, el inicio del transporte. El mapa "
        "se genera con **API_GoogleMaps** (TEC-05). Solo el cliente dueño de "
        "la reserva puede consultarla: una reserva ajena responde 404 igual "
        "que una inexistente.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": PuntoAbordajeResponseSchema,
            "description": "Punto de abordaje de la reserva.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Consulta del punto de abordaje exitosa",
                        "data": {
                            "id_reserva": 9001,
                            "nombre_punto": "Terminal de Armenia",
                            "latitud": 4.5339,
                            "longitud": -75.6811,
                            "fecha_abordaje": "2027-02-05",
                            "hora_abordaje": "07:00",
                            "url_mapa": "https://www.google.com/maps?q=4.5339,-75.6811",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "El identificador debe ser un entero positivo.",
            "El identificador de la reserva no es válido",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "La reserva no existe, es de otro cliente, está cancelada o aún no tiene punto de abordaje.",
            "No existe una reserva del cliente con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos o API_GoogleMaps no responden.",
            "No fue posible consultar el punto de abordaje",
        ),
    },
)
def consultar_punto_abordaje(
    id_reserva: str = Path(
        ...,
        description="Identificador entero positivo de la reserva.",
        json_schema_extra={"type": "integer"},
    ),
    claims: dict = Depends(autenticar_jwt),
    caso: ConsultarPuntoAbordajeUseCase = Depends(obtener_caso_consultar_abordaje),
) -> PuntoAbordajeResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_reserva, int(claims["sub"]))
    except IdentificadorReservaInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except (
        ReservaClienteNoEncontradaError,
        ReservaCanceladaAbordajeError,
        PuntoAbordajeNoDefinidoError,
    ) as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except (PersistenciaAbordajeError, ProveedorMapaAbordajeError) as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return PuntoAbordajeResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=PuntoAbordajeDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
