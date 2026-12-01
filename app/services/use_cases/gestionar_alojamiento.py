"""NEW-02: registro (POST) y edición (PUT) de alojamientos con sus habitaciones."""

from app.domain.exceptions.alojamiento import (
    AlojamientoDuplicadoError,
    AlojamientoNoEncontradoError,
    PersistenciaAlojamientoError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.alojamiento import (
    MENSAJE_ALOJAMIENTO_ACTUALIZADO,
    MENSAJE_ALOJAMIENTO_REGISTRADO,
    AlojamientoCreate,
    AlojamientoData,
    AlojamientoResponse,
)
from app.services.validators.alojamiento import (
    ValidadorAlojamiento,
    validar_id_alojamiento,
)


class RegistrarAlojamientoUseCase:
    def __init__(
        self,
        alojamientos: AlojamientoRepository,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._alojamientos = alojamientos
        self._validador = ValidadorAlojamiento(
            territorios, valores, PersistenciaAlojamientoError.REGISTRAR
        )

    def ejecutar(self, datos: AlojamientoCreate) -> AlojamientoResponse:
        alojamiento = self._validador.construir(datos)
        try:
            creado = self._alojamientos.crear(alojamiento)
        except AlojamientoDuplicadoError:
            raise
        except Exception as error:
            raise PersistenciaAlojamientoError(
                PersistenciaAlojamientoError.REGISTRAR
            ) from error
        return AlojamientoResponse(
            mensaje=MENSAJE_ALOJAMIENTO_REGISTRADO,
            data=AlojamientoData.desde_alojamiento(creado),
        )


class ActualizarAlojamientoUseCase:
    """Edita los datos conservando el id y el estado.

    Como el id no cambia, las asignaciones de paquetes que apunten a este
    alojamiento (HU-48) siguen siendo válidas.
    """

    def __init__(
        self,
        alojamientos: AlojamientoRepository,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._alojamientos = alojamientos
        self._validador = ValidadorAlojamiento(
            territorios, valores, PersistenciaAlojamientoError.ACTUALIZAR
        )

    def ejecutar(
        self, id_alojamiento: int | str, datos: AlojamientoCreate
    ) -> AlojamientoResponse:
        id_validado = validar_id_alojamiento(id_alojamiento)
        try:
            actual = self._alojamientos.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaAlojamientoError(
                PersistenciaAlojamientoError.ACTUALIZAR
            ) from error
        if actual is None:
            raise AlojamientoNoEncontradoError()

        alojamiento = self._validador.construir(
            datos, id_alojamiento=actual.id_alojamiento, estado=actual.estado
        )
        try:
            actualizado = self._alojamientos.actualizar(alojamiento)
        except (AlojamientoDuplicadoError, AlojamientoNoEncontradoError):
            raise
        except Exception as error:
            raise PersistenciaAlojamientoError(
                PersistenciaAlojamientoError.ACTUALIZAR
            ) from error
        return AlojamientoResponse(
            mensaje=MENSAJE_ALOJAMIENTO_ACTUALIZADO,
            data=AlojamientoData.desde_alojamiento(actualizado),
        )

