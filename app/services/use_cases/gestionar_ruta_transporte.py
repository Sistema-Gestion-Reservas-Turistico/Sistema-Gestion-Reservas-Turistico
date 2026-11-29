"""NEW-03: registro (POST) y edición (PUT) de rutas con sus paradas."""

from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.ruta_transporte import (
    PersistenciaRutaError,
    RutaDuplicadaError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.ruta_transporte import RutaTransporteRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.ruta_transporte import (
    MENSAJE_RUTA_ACTUALIZADA,
    MENSAJE_RUTA_REGISTRADA,
    RutaCreate,
    RutaData,
    RutaResponse,
)
from app.services.validators.ruta_transporte import ValidadorRuta, validar_id_ruta


class RegistrarRutaUseCase:
    def __init__(
        self,
        rutas: RutaTransporteRepository,
        destinos: DestinoRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._rutas = rutas
        self._validador = ValidadorRuta(destinos, valores, PersistenciaRutaError.REGISTRAR)

    def ejecutar(self, datos: RutaCreate) -> RutaResponse:
        ruta = self._validador.construir(datos)
        try:
            creada = self._rutas.crear(ruta)
        except RutaDuplicadaError:
            raise
        except Exception as error:
            raise PersistenciaRutaError(PersistenciaRutaError.REGISTRAR) from error
        return RutaResponse(mensaje=MENSAJE_RUTA_REGISTRADA, data=RutaData.desde_ruta(creada))


class ActualizarRutaUseCase:
    """Edita la ruta conservando su id, su estado y el vehículo asignado.

    Así las asignaciones ya hechas (HU-25) no cambian al editar.
    """

    def __init__(
        self,
        rutas: RutaTransporteRepository,
        destinos: DestinoRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._rutas = rutas
        self._validador = ValidadorRuta(destinos, valores, PersistenciaRutaError.ACTUALIZAR)

    def ejecutar(self, id_ruta: int | str, datos: RutaCreate) -> RutaResponse:
        id_validado = validar_id_ruta(id_ruta)
        try:
            actual = self._rutas.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaRutaError(PersistenciaRutaError.ACTUALIZAR) from error
        if actual is None:
            raise RutaNoEncontradaError()

        ruta = self._validador.construir(
            datos,
            id_ruta=actual.id_ruta,
            id_vehiculo=actual.id_vehiculo,
            estado=actual.estado,
        )
        try:
            actualizada = self._rutas.actualizar(ruta)
        except (RutaDuplicadaError, RutaNoEncontradaError):
            raise
        except Exception as error:
            raise PersistenciaRutaError(PersistenciaRutaError.ACTUALIZAR) from error
        return RutaResponse(
            mensaje=MENSAJE_RUTA_ACTUALIZADA, data=RutaData.desde_ruta(actualizada)
        )

