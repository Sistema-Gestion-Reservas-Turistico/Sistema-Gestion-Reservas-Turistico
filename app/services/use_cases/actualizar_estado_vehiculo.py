"""HU-23: el conductor activa o inactiva su propio vehículo."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from app.domain.entities.ruta_transporte import (
    ESTADO_VEHICULO_INACTIVO,
    ESTADOS_OPERATIVOS_VEHICULO,
)
from app.domain.exceptions.estado_vehiculo import (
    ESTADO_INVALIDO,
    DatosEstadoVehiculoInvalidosError,
    PersistenciaEstadoVehiculoError,
    VehiculoAjenoError,
    VehiculoConViajesProgramadosError,
)
from app.domain.exceptions.vinculo_transporte import VehiculoNoEncontradoError
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.domain.models.estado_vehiculo import (
    MENSAJE_ESTADO_ACTUALIZADO,
    MENSAJE_ESTADO_SIN_CAMBIOS,
    CambiarEstadoVehiculoCreate,
    EstadoVehiculoData,
    EstadoVehiculoResponse,
)


ZONA_HORARIA_COLOMBIA = timezone(timedelta(hours=-5), name="COT")
LONGITUD_MAXIMA_MOTIVO = 255


def ahora_en_colombia() -> datetime:
    return datetime.now(ZONA_HORARIA_COLOMBIA).replace(microsecond=0)


class ActualizarEstadoVehiculoUseCase:
    def __init__(
        self,
        vehiculos: VehiculoRepository,
        vinculos: VinculoTransporteRepository,
        ahora: Callable[[], datetime] = ahora_en_colombia,
    ) -> None:
        self._vehiculos = vehiculos
        self._vinculos = vinculos
        self._ahora = ahora

    def ejecutar(
        self,
        id_vehiculo: int | str,
        id_conductor: int,
        datos: CambiarEstadoVehiculoCreate,
    ) -> EstadoVehiculoResponse:
        # 1. Formato de la solicitud (400).
        id_validado = _validar_id_vehiculo(id_vehiculo)
        estado = _validar_estado(datos.estado)
        motivo = _validar_motivo(datos.motivo)

        # 2. Vehículo existente (404) y propio del conductor (403).
        try:
            vehiculo = self._vehiculos.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaEstadoVehiculoError() from error
        if vehiculo is None:
            raise VehiculoNoEncontradoError()
        if not vehiculo.pertenece_a(id_conductor):
            raise VehiculoAjenoError()

        # 3. Ya está en ese estado: 200 sin cambios.
        if vehiculo.estado == estado:
            return EstadoVehiculoResponse(
                mensaje=MENSAJE_ESTADO_SIN_CAMBIOS,
                data=EstadoVehiculoData.desde_vehiculo(vehiculo),
            )

        momento = self._ahora()
        # 4. Para inactivarlo no debe tener viajes programados (409).
        if estado == ESTADO_VEHICULO_INACTIVO and self._tiene_viajes_programados(
            id_validado, momento
        ):
            raise VehiculoConViajesProgramadosError()

        # 5. Registro del cambio.
        try:
            actualizado = self._vehiculos.actualizar_estado(
                id_validado, estado, motivo, momento
            )
        except Exception as error:
            raise PersistenciaEstadoVehiculoError() from error
        if actualizado is None:
            raise VehiculoNoEncontradoError()

        return EstadoVehiculoResponse(
            mensaje=MENSAJE_ESTADO_ACTUALIZADO,
            data=EstadoVehiculoData.desde_vehiculo(actualizado),
        )

    def _tiene_viajes_programados(self, id_vehiculo: int, momento: datetime) -> bool:
        """Asignaciones vigentes (HU-25 / HU-47) que aún no han terminado."""
        hoy = momento.astimezone(ZONA_HORARIA_COLOMBIA).date()
        try:
            vinculos = self._vinculos.listar_por_vehiculo(id_vehiculo)
        except Exception as error:
            raise PersistenciaEstadoVehiculoError() from error
        return any(v.vigente and v.fecha_fin >= hoy for v in vinculos)


def _validar_id_vehiculo(id_vehiculo: int | str) -> int:
    if isinstance(id_vehiculo, str):
        texto = id_vehiculo.strip()
        id_vehiculo = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_vehiculo, bool) or not isinstance(id_vehiculo, int) or id_vehiculo <= 0:
        raise DatosEstadoVehiculoInvalidosError(
            "El identificador del vehículo no es válido"
        )
    return id_vehiculo


def _validar_estado(estado: str | None) -> str:
    if not isinstance(estado, str):
        raise DatosEstadoVehiculoInvalidosError(ESTADO_INVALIDO)
    codigo = estado.strip().upper()
    if codigo not in ESTADOS_OPERATIVOS_VEHICULO:
        raise DatosEstadoVehiculoInvalidosError(ESTADO_INVALIDO)
    return codigo


def _validar_motivo(motivo: str | None) -> str | None:
    if motivo is None or not motivo.strip():
        return None
    texto = " ".join(motivo.split())
    if len(texto) > LONGITUD_MAXIMA_MOTIVO:
        raise DatosEstadoVehiculoInvalidosError(
            f"El motivo no puede superar {LONGITUD_MAXIMA_MOTIVO} caracteres"
        )
    return texto
