"""HU-39: el administrador marca una habitación como LIMPIA, EN_LIMPIEZA o
FUERA_DE_SERVICIO y el sistema recalcula si puede recibir huéspedes."""

from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.domain.entities.huesped import ESTADOS_LIMPIEZA
from app.domain.exceptions.estado_habitacion import (
    DatosEstadoHabitacionInvalidosError,
    HabitacionNoEncontradaError,
    HabitacionOcupadaFueraDeServicioError,
    PersistenciaEstadoHabitacionError,
)
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.models.estado_habitacion import (
    MENSAJE_ESTADO_ACTUALIZADO,
    MENSAJE_ESTADO_SIN_CAMBIOS,
    EstadoHabitacionData,
    EstadoHabitacionResponse,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


class ActualizarEstadoHabitacionUseCase:
    def __init__(
        self, habitaciones: HuespedRepository, ahora: Callable[[], datetime] = ahora_en_colombia
    ) -> None:
        self._habitaciones = habitaciones
        self._ahora = ahora

    def ejecutar(self, id_habitacion: int | str, estado_limpieza: Any) -> EstadoHabitacionResponse:
        # 1. Formato (400).
        id_validado = _validar_id(id_habitacion)
        estado = _validar_estado(estado_limpieza)

        # 2. Habitación existente (404), ocupada no va a FUERA_DE_SERVICIO (409).
        ahora = self._ahora()
        try:
            habitacion, cambio = self._habitaciones.actualizar_limpieza(id_validado, estado, ahora)
        except (HabitacionNoEncontradaError, HabitacionOcupadaFueraDeServicioError):
            raise
        except Exception as error:
            raise PersistenciaEstadoHabitacionError() from error

        # Sin cambios: se informa la última actualización (o ahora, si nunca se cambió).
        fecha = habitacion.fecha_actualizacion or ahora
        return EstadoHabitacionResponse(
            mensaje=MENSAJE_ESTADO_ACTUALIZADO if cambio else MENSAJE_ESTADO_SIN_CAMBIOS,
            data=EstadoHabitacionData(
                id_habitacion=habitacion.id_habitacion,
                numero=habitacion.numero,
                estado_limpieza=habitacion.limpieza,
                disponible_para_huespedes=habitacion.disponible_para_huespedes,
                fecha_actualizacion=fecha.isoformat(timespec="seconds"),
            ),
        )


def _validar_id(id_habitacion: int | str) -> int:
    if isinstance(id_habitacion, str):
        texto = id_habitacion.strip()
        id_habitacion = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_habitacion, bool) or not isinstance(id_habitacion, int) or id_habitacion <= 0:
        raise DatosEstadoHabitacionInvalidosError("El identificador de la habitación no es válido")
    return id_habitacion


def _validar_estado(estado: Any) -> str:
    if estado is None or (isinstance(estado, str) and not estado.strip()):
        raise DatosEstadoHabitacionInvalidosError("Debe indicar el estado de limpieza")
    codigo = estado.strip().upper() if isinstance(estado, str) else ""
    if codigo not in ESTADOS_LIMPIEZA:
        raise DatosEstadoHabitacionInvalidosError("El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO")
    return codigo
