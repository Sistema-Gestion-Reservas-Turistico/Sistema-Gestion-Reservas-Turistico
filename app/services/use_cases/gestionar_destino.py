"""NEW-01: registro (POST) y edición (PUT) de destinos turísticos."""

from app.domain.exceptions.destino import DestinoNoEncontradoError
from app.domain.exceptions.gestion_destino import (
    DestinoDuplicadoError,
    PersistenciaDestinoError,
)
from app.domain.interfaces.destino import DestinoRepository
from app.domain.interfaces.territorio import TerritorioRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.destino import (
    MENSAJE_DESTINO_ACTUALIZADO,
    MENSAJE_DESTINO_REGISTRADO,
    DestinoCreate,
    DestinoGestionData,
    DestinoGestionResponse,
)
from app.services.validators.destino import validar_id_destino
from app.services.validators.gestion_destino import ValidadorDestino


class RegistrarDestinoUseCase:
    """Crea el destino ACTIVO con coordenadas PENDIENTES (se registran en HU-12)."""

    def __init__(
        self,
        destinos: DestinoRepository,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._destinos = destinos
        self._validador = ValidadorDestino(
            territorios, valores, PersistenciaDestinoError.REGISTRAR
        )

    def ejecutar(self, datos: DestinoCreate) -> DestinoGestionResponse:
        destino = self._validador.construir(datos)
        try:
            creado = self._destinos.crear(destino)
        except DestinoDuplicadoError:
            raise
        except Exception as error:
            raise PersistenciaDestinoError(PersistenciaDestinoError.REGISTRAR) from error
        return DestinoGestionResponse(
            mensaje=MENSAJE_DESTINO_REGISTRADO,
            data=DestinoGestionData.desde_destino(creado),
        )


class ActualizarDestinoUseCase:
    """Edita el destino con el mismo cuerpo y las mismas validaciones del registro.

    Conserva el id, así que los paquetes que ya lo usan siguen apuntando a él.
    """

    def __init__(
        self,
        destinos: DestinoRepository,
        territorios: TerritorioRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._destinos = destinos
        self._validador = ValidadorDestino(
            territorios, valores, PersistenciaDestinoError.ACTUALIZAR
        )

    def ejecutar(
        self, id_destino: int | str, datos: DestinoCreate
    ) -> DestinoGestionResponse:
        id_validado = validar_id_destino(id_destino)
        try:
            actual = self._destinos.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaDestinoError(PersistenciaDestinoError.ACTUALIZAR) from error
        if actual is None:
            raise DestinoNoEncontradoError()

        destino = self._validador.construir(datos, actual=actual)
        try:
            actualizado = self._destinos.actualizar(destino)
        except (DestinoDuplicadoError, DestinoNoEncontradoError):
            raise
        except Exception as error:
            raise PersistenciaDestinoError(PersistenciaDestinoError.ACTUALIZAR) from error
        return DestinoGestionResponse(
            mensaje=MENSAJE_DESTINO_ACTUALIZADO,
            data=DestinoGestionData.desde_destino(actualizado),
        )
