"""HU-36: el guía ve el estado actual de las habitaciones asignadas a su
tour: ocupación, limpieza (HU-39) y quiénes las ocupan.

Cada consulta lee el estado del momento; la pantalla del guía la repite
periódicamente (sin websockets por ahora).
"""

from app.domain.entities.huesped import OCUPACION_LIBRE, OCUPACION_OCUPADA, Habitacion, Huesped
from app.domain.exceptions.habitaciones_tour import (
    IdentificadorTourInvalidoError,
    PersistenciaHabitacionesTourError,
    TourDelGuiaNoEncontradoError,
)
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.interfaces.tour import TourRepository
from app.domain.models.habitaciones_tour import (
    MENSAJE_HABITACIONES_TOUR,
    MENSAJE_TOUR_SIN_HABITACIONES,
    HabitacionesTourData,
    HabitacionesTourResponse,
    HabitacionTourData,
)


class ConsultarHabitacionesTourUseCase:
    def __init__(self, tours: TourRepository, huespedes: HuespedRepository) -> None:
        self._tours = tours
        self._huespedes = huespedes

    def ejecutar(self, id_tour: int | str, id_guia: int) -> HabitacionesTourResponse:
        # 1. Identificador (400).
        id_validado = _validar_id(id_tour)

        try:
            # 2. Tour del guía autenticado (404 si no existe o es de otro guía).
            tour = self._tours.obtener(id_validado)
            if tour is None or not tour.es_del_guia(id_guia):
                raise TourDelGuiaNoEncontradoError()
            # 3. Estado actual de sus habitaciones y quiénes las ocupan.
            habitaciones = self._huespedes.habitaciones_con_huespedes(tour.habitaciones)
        except TourDelGuiaNoEncontradoError:
            raise
        except Exception as error:
            raise PersistenciaHabitacionesTourError() from error

        detalle = sorted(
            (_armar(habitacion, ocupantes) for habitacion, ocupantes in habitaciones),
            key=lambda h: (len(h.numero), h.numero),  # "101" antes que "1001"
        )
        return HabitacionesTourResponse(
            mensaje=MENSAJE_HABITACIONES_TOUR if detalle else MENSAJE_TOUR_SIN_HABITACIONES,
            success=bool(detalle),
            data=HabitacionesTourData(
                id_tour=tour.id_tour,
                id_alojamiento=tour.id_alojamiento,
                total=len(detalle),
                habitaciones=detalle,
            ),
        )


def _armar(habitacion: Habitacion, ocupantes: list[Huesped]) -> HabitacionTourData:
    return HabitacionTourData(
        numero=habitacion.numero,
        tipo_habitacion=habitacion.tipo_habitacion,
        # Solo LIBRE u OCUPADA, como pide el contrato.
        estado_ocupacion=OCUPACION_OCUPADA if habitacion.ocupada else OCUPACION_LIBRE,
        estado_limpieza=habitacion.limpieza,
        huespedes=[nombre for huesped in ocupantes for nombre in huesped.nombres],
    )


def _validar_id(id_tour: int | str) -> int:
    if isinstance(id_tour, str):
        texto = id_tour.strip()
        id_tour = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_tour, bool) or not isinstance(id_tour, int) or id_tour <= 0:
        raise IdentificadorTourInvalidoError()
    return id_tour
