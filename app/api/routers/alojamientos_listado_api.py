from dataclasses import asdict

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies.alojamientos import obtener_caso_listar_alojamientos
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.listado_alojamientos import (
    ErrorListadoAlojamientosResponseSchema,
    ListadoAlojamientosDataSchema,
    ListadoAlojamientosResponseSchema,
)
from app.domain.exceptions.listado_alojamientos import (
    ParametroListadoInvalidoError,
    PersistenciaListadoAlojamientosError,
)
from app.services.use_cases.consultar_listado_alojamientos import (
    ConsultarListadoAlojamientosUseCase,
)


router = APIRouter(prefix="/api/v1/alojamiento/catalogo", tags=["Alojamientos"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorListadoAlojamientosResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


def _entero(descripcion: str, ejemplo: int) -> dict:
    # Se reciben como texto para responder 400 con un mensaje que nombre el
    # parámetro, en lugar del 422 genérico de FastAPI.
    return {"description": descripcion, "json_schema_extra": {"type": "integer", "example": ejemplo}}


@router.get(
    "",
    response_model=ListadoAlojamientosResponseSchema,
    summary="Consultar listado de alojamientos",
    description=(
        "Permite comparar hospedajes antes de entrar a la ficha.\n\n"
        "**Entrada (query, opcionales):** `id_municipio`, `pagina` (por "
        "defecto 1) y `tamano` (por defecto 10), enteros mayores a 0.\n\n"
        "**Salida:** `id_municipio`, `pagina`, `total` (alojamientos que "
        "cumplen el filtro, sumando todas las páginas) y "
        "`alojamientos[id_alojamiento, nombre, municipio, precio_desde, "
        "imagen_url]`.\n\n"
        "Solo se listan alojamientos **activos** de municipios **habilitados** "
        "(HU-14); sin `id_municipio`, todos. `precio_desde` es el menor "
        "precio por noche de sus tipos de habitación e `imagen_url`, su foto "
        "principal. Si ninguno coincide (o la página no tiene resultados) se "
        "responde 200 con lista vacía, `success: false` y `errorCode: "
        "NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": ListadoAlojamientosResponseSchema,
            "description": "Alojamientos encontrados (puede no haber ninguno).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_resultados": {
                            "summary": "Dos alojamientos de Armenia",
                            "value": {
                                "mensaje": "Consulta de alojamientos exitosa",
                                "data": {
                                    "id_municipio": 63001,
                                    "pagina": 1,
                                    "total": 2,
                                    "alojamientos": [
                                        {"id_alojamiento": 27, "nombre": "Hotel Aliado Central", "municipio": "Armenia", "precio_desde": 180000, "imagen_url": "https://cdn.example.com/hoteles/27/principal.jpg"},
                                        {"id_alojamiento": 31, "nombre": "Hostal del Café", "municipio": "Armenia", "precio_desde": 120000, "imagen_url": "https://cdn.example.com/hoteles/31/principal.jpg"},
                                    ],
                                },
                                "success": True,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Municipio sin alojamientos",
                            "value": {
                                "mensaje": "No existen alojamientos disponibles para los criterios indicados",
                                "data": {"id_municipio": 63130, "pagina": 1, "total": 0, "alojamientos": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "pagina, tamano o id_municipio no son enteros mayores a 0.",
            "El parámetro pagina debe ser un entero mayor a 0",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar los alojamientos",
        ),
    },
)
def listar_alojamientos(
    id_municipio: str | None = Query(None, **_entero("Municipio a filtrar.", 63001)),
    pagina: str | None = Query(None, **_entero("Página a consultar; por defecto 1.", 1)),
    tamano: str | None = Query(None, **_entero("Alojamientos por página; por defecto 10.", 10)),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarListadoAlojamientosUseCase = Depends(obtener_caso_listar_alojamientos),
) -> ListadoAlojamientosResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_municipio, pagina, tamano)
    except ParametroListadoInvalidoError as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except PersistenciaListadoAlojamientosError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return ListadoAlojamientosResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=ListadoAlojamientosDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
