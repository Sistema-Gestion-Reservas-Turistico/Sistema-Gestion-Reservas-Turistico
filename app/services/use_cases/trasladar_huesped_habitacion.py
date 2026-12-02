"""HU-38: el guía traslada a un huésped de su tour a otra habitación libre,
limpia y con capacidad del mismo alojamiento."""

from collections.abc import Callable
from datetime import datetime
from typing import Any

from app.domain.exceptions.cargo_huesped import HuespedDelGuiaNoEncontradoError
from app.domain.exceptions.traslado_habitacion import (
    DatosTrasladoInvalidosError,
    HabitacionDestinoNoEncontradaError,
    HabitacionNoDisponibleError,
    HuespedSinHabitacionError,
    PersistenciaTrasladoError,
)
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.models.traslado_habitacion import (
    MENSAJE_HUESPED_TRASLADADO,
    MOTIVO_POR_DEFECTO,
    TrasladarHuespedCreate,
    TrasladoHabitacionData,
    TrasladoHabitacionResponse,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia
from app.services.use_cases.registrar_cargo_huesped import validar_id_huesped


LONGITUD_MAXIMA_MOTIVO = 200


class TrasladarHuespedHabitacionUseCase:
    def __init__(
        self, huespedes: HuespedRepository, ahora: Callable[[], datetime] = ahora_en_colombia
    ) -> None:
        self._huespedes = huespedes
        self._ahora = ahora

    def ejecutar(self, id_huesped: int | str, id_guia: int, datos: TrasladarHuespedCreate) -> TrasladoHabitacionResponse:
        # 1. Formato (400).
        id_huesped = validar_id_huesped(id_huesped)
        id_destino = _validar_destino(datos.id_habitacion_destino)
        motivo = _validar_motivo(datos.motivo)

        try:
            # 2. Huésped de un tour del guía y habitación existente (404).
            huesped = self._huespedes.obtener(id_huesped)
            if huesped is None or not huesped.es_del_guia(id_guia):
                raise HuespedDelGuiaNoEncontradoError()
            if self._huespedes.obtener_habitacion(id_destino) is None:
                raise HabitacionDestinoNoEncontradaError()
            if huesped.id_habitacion == id_destino:
                raise DatosTrasladoInvalidosError("La habitación de destino es la misma que ocupa el huésped")
            # 3. Disponibilidad (409) y traslado, en un solo paso.
            anterior, nueva = self._huespedes.trasladar(id_huesped, id_destino)
        except (
            HuespedDelGuiaNoEncontradoError,
            HabitacionDestinoNoEncontradaError,
            DatosTrasladoInvalidosError,
            HabitacionNoDisponibleError,
            HuespedSinHabitacionError,
        ):
            raise
        except Exception as error:
            raise PersistenciaTrasladoError() from error

        return TrasladoHabitacionResponse(
            mensaje=MENSAJE_HUESPED_TRASLADADO,
            data=TrasladoHabitacionData(
                id_huesped=id_huesped,
                habitacion_anterior=anterior.numero,
                habitacion_nueva=nueva.numero,
                tipo_habitacion=nueva.tipo_habitacion,
                motivo=motivo,
                fecha_traslado=self._ahora().isoformat(timespec="seconds"),
            ),
        )


def _validar_destino(valor: Any) -> int:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise DatosTrasladoInvalidosError("Debe indicar la habitación de destino")
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosTrasladoInvalidosError("El identificador de la habitación de destino debe ser un entero positivo")
    return valor


def _validar_motivo(motivo: Any) -> str:
    if motivo is not None and not isinstance(motivo, str):
        raise DatosTrasladoInvalidosError("El motivo del traslado debe ser texto")
    texto = " ".join(motivo.split()) if motivo else ""
    if len(texto) > LONGITUD_MAXIMA_MOTIVO:
        raise DatosTrasladoInvalidosError(
            f"El motivo del traslado no puede superar {LONGITUD_MAXIMA_MOTIVO} caracteres"
        )
    return texto or MOTIVO_POR_DEFECTO
