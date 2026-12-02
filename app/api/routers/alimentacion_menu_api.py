from dataclasses import asdict

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies.alimentacion import obtener_caso_consultar_menu
from app.api.dependencies.autorizacion import autenticar_jwt
from app.api.responses import JSONResponse, api_error_response
from app.api.schemas.menu_restaurante import (
    CartaRestauranteDataSchema,
    CartaRestauranteResponseSchema,
    ErrorCartaRestauranteResponseSchema,
)
from app.domain.exceptions.alimentacion_paquete import RestauranteNoEncontradoError
from app.domain.exceptions.menu_restaurante import (
    DatosMenuInvalidosError,
    EtiquetaDietaInexistenteError,
    PersistenciaMenuError,
)
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase


router = APIRouter(prefix="/api/v1/alimentacion", tags=["Alimentación"])


def _error_doc(descripcion: str, mensaje: str) -> dict:
    return {
        "model": ErrorCartaRestauranteResponseSchema,
        "description": descripcion,
        "content": {
            "application/json": {
                "example": {"mensaje": mensaje, "data": None, "success": False}
            }
        },
    }


_ITEM_EJEMPLO = {
    "id_item": 1031,
    "nombre": "Ensalada de quinua",
    "precio": 18000,
    "etiquetas_dieta": [{"codigo": "VEGETARIANA", "nombre": "Vegetariana"}],
    "alergenos": [],
}


@router.get(
    "/menu",
    response_model=CartaRestauranteResponseSchema,
    summary="Consultar carta con etiquetas de dieta",
    description=(
        "Ayuda al cliente a elegir con seguridad los platillos aptos para su "
        "dieta.\n\n"
        "**Entrada (query):** `id_restaurante` (obligatorio) y `etiqueta` "
        "(opcional; código de RESTRICCION_ALIMENTARIA, p. ej. VEGETARIANA).\n\n"
        "**Salida:** `id_restaurante`, `etiqueta_filtro`, `total_items` e "
        "`items[id_item, nombre, precio, etiquetas_dieta[codigo, nombre], "
        "alergenos]`.\n\n"
        "Solo se muestran ítems **DISPONIBLES** de un restaurante activo; los "
        "pausados (HU-45) o agotados no aparecen. Con `etiqueta` se devuelven "
        "solo los ítems que la tienen. Sin resultados se responde 200 con "
        "lista vacía, `success: false` y `errorCode: NO_RESULTS`.\n\n"
        "**Seguridad:** requiere un JWT válido."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": CartaRestauranteResponseSchema,
            "description": "Carta del restaurante (puede no haber platillos).",
            "content": {
                "application/json": {
                    "examples": {
                        "con_resultados": {
                            "summary": "Platillos vegetarianos",
                            "value": {
                                "mensaje": "Consulta de carta con etiquetas de dieta exitosa",
                                "data": {"id_restaurante": 12, "etiqueta_filtro": "VEGETARIANA", "total_items": 1, "items": [_ITEM_EJEMPLO]},
                                "success": True,
                            },
                        },
                        "sin_resultados": {
                            "summary": "Ningún platillo con la etiqueta",
                            "value": {
                                "mensaje": "No existen platillos con la etiqueta indicada en el restaurante",
                                "data": {"id_restaurante": 12, "etiqueta_filtro": "VEGETARIANA", "total_items": 0, "items": []},
                                "success": False,
                            },
                        },
                    }
                }
            },
        },
        status.HTTP_400_BAD_REQUEST: _error_doc(
            "Etiqueta inexistente en RESTRICCION_ALIMENTARIA o falta id_restaurante.",
            "La etiqueta de dieta indicada no existe en el catálogo de parámetros",
        ),
        status.HTTP_401_UNAUTHORIZED: _error_doc(
            "Token JWT requerido o inválido.", "Authentication is required"
        ),
        status.HTTP_404_NOT_FOUND: _error_doc(
            "El restaurante no existe o está inactivo.",
            "No existe un restaurante activo con el identificador indicado",
        ),
        status.HTTP_503_SERVICE_UNAVAILABLE: _error_doc(
            "La base de datos no está disponible.",
            "No fue posible consultar la carta del restaurante",
        ),
    },
)
def consultar_menu(
    # Texto para responder 400 con mensaje propio en vez del 422 genérico.
    id_restaurante: str | None = Query(
        None,
        description="Obligatorio. Restaurante aliado activo.",
        json_schema_extra={"type": "integer", "example": 12},
    ),
    etiqueta: str | None = Query(
        None,
        description="Opcional. Código de RESTRICCION_ALIMENTARIA (p. ej. VEGETARIANA).",
        examples=["VEGETARIANA"],
    ),
    _: dict = Depends(autenticar_jwt),
    caso: ConsultarMenuRestauranteUseCase = Depends(obtener_caso_consultar_menu),
) -> CartaRestauranteResponseSchema | JSONResponse:
    try:
        respuesta = caso.ejecutar(id_restaurante, etiqueta)
    except (DatosMenuInvalidosError, EtiquetaDietaInexistenteError) as error:
        return _error(status.HTTP_400_BAD_REQUEST, str(error))
    except RestauranteNoEncontradoError as error:
        return _error(status.HTTP_404_NOT_FOUND, str(error))
    except PersistenciaMenuError as error:
        return _error(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))

    return CartaRestauranteResponseSchema(
        success=respuesta.success,
        message=respuesta.mensaje,
        errorCode=None if respuesta.success else "NO_RESULTS",
        data=CartaRestauranteDataSchema(**asdict(respuesta.data)),
    )


def _error(status_code: int, mensaje: str) -> JSONResponse:
    return api_error_response(status_code, mensaje, traducir=False)
