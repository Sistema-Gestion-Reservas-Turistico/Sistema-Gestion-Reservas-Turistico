from fastapi import APIRouter, Depends, status

from app.api.dependencies.autorizacion import autorizar_administrador_jwt
from app.api.dependencies.paquetes import obtener_caso_estructurar_paquete
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.paquete_turistico import (
    ErrorPaqueteResponseSchema,
    EstructurarPaqueteRequest,
    EstructurarPaqueteResponseSchema,
    PaqueteTuristicoDataSchema,
)
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.paquete_turistico import (
    DatosPaqueteInvalidosError,
    PaqueteDuplicadoError,
    PersistenciaPaqueteError,
)
from app.domain.models.paquete_turistico import (
    EstructurarPaqueteCreate,
    RecomendacionCreate,
)
from app.services.use_cases.estructurar_paquete_turistico import (
    EstructurarPaqueteTuristicoUseCase,
)


router = APIRouter(prefix="/api/v1/paquetes/admin", tags=["Paquetes turísticos"])


def _ejemplo_error(mensaje: str) -> dict:
    return {"mensaje": mensaje, "data": None, "success": False}


def _respuesta_error(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorPaqueteResponseSchema,
        "description": descripcion,
        "content": {"application/json": {"example": _ejemplo_error(mensaje)}},
    }


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=EstructurarPaqueteResponseSchema,
    responses={
        status.HTTP_201_CREATED: {
            "model": EstructurarPaqueteResponseSchema,
            "description": "Paquete creado en estado BORRADOR.",
            "content": {
                "application/json": {
                    "example": {
                        "mensaje": "Paquete turístico estructurado exitosamente",
                        "data": {
                            "id_paquete": 301,
                            "nombre": "Aventura en el Eje Cafetero",
                            "id_destino": 15,
                            "categoria": "AVENTURA",
                            "nivel_exigencia": "MEDIO",
                            "fecha_inicio": "2027-02-05",
                            "fecha_fin": "2027-02-08",
                            "duracion_dias": 4,
                            "cupo_maximo": 30,
                            "estado": "BORRADOR",
                        },
                        "success": True,
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _respuesta_error(
            "Fechas, cupo, categoría, nivel de exigencia u otro campo inválido.",
            "Las fechas de inicio y fin son obligatorias",
        ),
        status.HTTP_401_UNAUTHORIZED: _respuesta_error(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_403_FORBIDDEN: _respuesta_error(
            "Se requiere rol Administrador.",
            "No tiene permisos para realizar esta acción",
        ),
        status.HTTP_404_NOT_FOUND: _respuesta_error(
            "El destino no existe o está inactivo.",
            "No existe un destino activo con el identificador indicado",
        ),
        status.HTTP_409_CONFLICT: _respuesta_error(
            "Ya existe un paquete con el mismo nombre y fechas.",
            "Ya existe un paquete turístico con el mismo nombre y las mismas fechas",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _respuesta_error(
            "No hay conexión con la base de datos.",
            "No fue posible estructurar el paquete turístico",
        ),
    },
    summary="Estructurar paquete turístico",
    description=(
        "Crea la base de un paquete turístico (datos generales, destino, "
        "categoría, nivel de exigencia, fechas, cupo y condiciones) sobre la "
        "que luego se vinculan transporte, alojamiento y alimentación. "
        "El paquete queda en estado BORRADOR y no es visible para los "
        "clientes hasta su publicación (HU-50). duracion_dias se calcula a "
        "partir de las fechas, contando el día de inicio y el de fin."
    ),
)
def estructurar_paquete(
    solicitud: EstructurarPaqueteRequest,
    _: None = Depends(autorizar_administrador_jwt),
    caso: EstructurarPaqueteTuristicoUseCase = Depends(
        obtener_caso_estructurar_paquete
    ),
) -> EstructurarPaqueteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(
            _a_dominio(solicitud)
        )
    except DatosPaqueteInvalidosError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except DestinoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PaqueteDuplicadoError as error:
        return _error(status.HTTP_409_CONFLICT, str(error))
    except PersistenciaPaqueteError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    datos = respuesta.data
    return EstructurarPaqueteResponseSchema(
        success=True,
        message=respuesta.mensaje,
        data=PaqueteTuristicoDataSchema(
            id_paquete=datos.id_paquete,
            nombre=datos.nombre,
            id_destino=datos.id_destino,
            categoria=datos.categoria,
            nivel_exigencia=datos.nivel_exigencia,
            fecha_inicio=datos.fecha_inicio,
            fecha_fin=datos.fecha_fin,
            duracion_dias=datos.duracion_dias,
            cupo_maximo=datos.cupo_maximo,
            estado=datos.estado,
        ),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)


def _a_dominio(solicitud: EstructurarPaqueteRequest) -> EstructurarPaqueteCreate:
    datos = solicitud.model_dump(exclude={"recomendaciones"})
    recomendaciones = (
        [RecomendacionCreate(**r.model_dump()) for r in solicitud.recomendaciones]
        if solicitud.recomendaciones is not None
        else None
    )
    return EstructurarPaqueteCreate(**datos, recomendaciones=recomendaciones)
