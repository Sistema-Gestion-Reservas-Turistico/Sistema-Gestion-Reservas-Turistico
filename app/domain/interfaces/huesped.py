from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime

from app.domain.entities.huesped import CargoHuesped, Habitacion, Huesped


class HuespedRepository(ABC):
    """Huéspedes, la habitación que ocupan (HU-38) y sus cargos (HU-37)."""

    @abstractmethod
    def obtener(self, id_huesped: int) -> Huesped | None:
        raise NotImplementedError

    @abstractmethod
    def registrar_cargo(self, cargo: CargoHuesped) -> tuple[CargoHuesped, int]:
        """Asigna el id, guarda el cargo y devuelve el total del huésped.

        Revisa el estado de cuenta en el mismo paso que guarda: lanza
        ``EstadoCuentaCerradoError`` si está cerrado.
        """
        raise NotImplementedError

    def listar_por_guia(self, id_guia: int) -> list[Huesped]:
        """Huéspedes de los tours que acompaña el guía (NEW-04)."""
        raise NotImplementedError

    @abstractmethod
    def listar_cargos(self, id_huesped: int) -> list[CargoHuesped]:
        raise NotImplementedError

    @abstractmethod
    def obtener_habitacion(self, id_habitacion: int) -> Habitacion | None:
        raise NotImplementedError

    @abstractmethod
    def trasladar(self, id_huesped: int, id_habitacion_destino: int) -> tuple[Habitacion, Habitacion]:
        """Mueve al huésped y devuelve (habitación anterior, nueva) ya actualizadas.

        Revisa la disponibilidad en el mismo paso que guarda: lanza
        ``HabitacionNoDisponibleError`` o ``HuespedSinHabitacionError``. La
        anterior queda LIBRE y EN_LIMPIEZA; la nueva, OCUPADA.
        """
        raise NotImplementedError

    def actualizar_limpieza(
        self, id_habitacion: int, estado: str, ahora: datetime
    ) -> tuple[Habitacion, bool]:
        """HU-39: cambia el estado de limpieza; devuelve (habitación, si cambió).

        Revisa y guarda en el mismo paso: lanza ``HabitacionNoEncontradaError``
        o ``HabitacionOcupadaFueraDeServicioError``.
        """
        raise NotImplementedError

    def habitaciones_con_huespedes(
        self, ids_habitacion: Iterable[int]
    ) -> list[tuple[Habitacion, list[Huesped]]]:
        """HU-36: estado actual de cada habitación y quiénes la ocupan.

        Lee todo en un mismo paso, para que un traslado simultáneo (HU-38) no
        deje a un huésped en dos habitaciones ni en ninguna. Omite los ids que
        no existen.
        """
        raise NotImplementedError

    def crear_habitacion_si_no_existe(self, habitacion: Habitacion) -> None:
        """Para datos de demostración y pruebas."""
        raise NotImplementedError

    def crear_si_no_existe(self, huesped: Huesped, cargos: Iterable[CargoHuesped] = ()) -> None:
        """Para datos de demostración y pruebas."""
        raise NotImplementedError
