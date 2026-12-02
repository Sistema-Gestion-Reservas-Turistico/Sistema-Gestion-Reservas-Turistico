from dataclasses import asdict

from fastapi import APIRouter, Depends, Path, Query, status

from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.dependencies.habitaciones import obtener_caso_consultar_habitaciones
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.habitaciones_alojamiento import (
    ErrorHabitacionesAlojamientoResponseSchema,
    HabitacionesAlojamientoDataSchema,
    HabitacionesAlojamientoResponseSchema,
)
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
)
from app.domain.exceptions.habitaciones_alojamiento import (
    PersistenciaHabitacionesError,
    PersonasInvalidasError,
)
from app.services.use_cases.consultar_habitaciones_alojamiento import (
    ConsultarHabitacionesAlojamientoUseCase,
)


router = APIRouter(prefix="/api/v1/alojamiento/catalogo", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorHabitacionesAlojamientoResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


@router.get(
    "/{id_alojamiento}/habitaciones",
    response_model=HabitacionesAlojamientoResponseSchema,
    summary="Consultar tipos de habitación",
    description=(
        "Ayuda al cliente a elegir la acomodación acorde con el tamaño de su "
        "grupo.\n\n"
        "**Entrada:** `id_alojamiento` (ruta) y `personas` (opcional, entero "
        "mayor a 0).\n\n"
        "**Salida:** `id_alojamiento`, `personas`, `total` y "
        "`habitaciones[tipo_habitacion, nombre, capacidad_personas, "
        "disponibles, precio_noche]`, de menor a mayor capacidad.\n\n"
        "Con `personas` se excluyen los tipos cuya capacidad es menor (p. ej. "
        "SENCILLA para 3 personas); sin él se devuelven todos. El nombre sale "
        "de la categoría TIPO_HABITACION. `disponibles` son las habitaciones "
        "libres **esta noche** según API_INT_DispoHotel (inventario menos lo "
        "asignado a paquetes, HU-48). Si ningún tipo cubre al grupo se "
        "responde 200 con lista vacía, `success: false` y `errorCode: "
        "NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": HabitacionesAlojamientoResponseSchema,
            "description": "Tipos de habitación (puede no haber ninguno para el grupo).",
            "content": {
                "application/json": {
                    "examples": {
                        "para_tres_personas": {
                            "summary": "Triple y Familiar para 3 personas",
                            "value": {
                                "mensaje": "Consulta de habitaciones exitosa",
                                "data": {
                                    "id_alojamiento": 27,
                                    "personas": 3,
                                    "total": 2,
                                    "habitaciones": [
                                        {"tipo_habitacion": "TRIPLE", "nombre": "Triple", "capacidad_personas": 3, "disponibles": 6, "precio_noche": 260000},
                                        {"tipo_habitacion": "FAMILIAR", "nombre": "Familiar", "capacidad_personas": 4, "disponibles": 3, "precio_noche": 320000},
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Ningún tipo cubre al grupo",
                            "value": {
                                "mensaje": "No existen habitaciones para el número de personas indicado",
                                "data": {"id_alojamiento": 27, "personas": 12, "total": 0, "habitaciones": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "personas no es un entero mayor a 0, o el identificador es inválido.",
            "El número de personas debe ser un entero mayor a 0",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El alojamiento no existe o está inactivo.",
            "No existe un alojamiento activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los tipos de habitación",
        ),
    },
)
def consultar_habitaciones(
    id_alojamiento: str = Path(
        ...,
        description="Identificador entero positivo del alojamiento.",
        json_schema_extra={"type": "integer"},
    ),
    # Texto para responder 400 con mensaje propio en vez del 422 genérico.
    personas: str | None = Query(
        None,
        description="Número de personas del grupo; entero mayor a 0.",
        json_schema_extra={"type": "integer", "example": 3},
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarHabitacionesAlojamientoUseCase = Depends(obtener_caso_consultar_habitaciones),
) -> HabitacionesAlojamientoResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_alojamiento, personas)
    except (IdentificadorAlojamientoInvalidoError, PersonasInvalidasError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except AlojamientoActivoNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaHabitacionesError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return HabitacionesAlojamientoResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=HabitacionesAlojamientoDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
