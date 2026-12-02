from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento


class AsignacionAlojamientoRepository(ABC):
    @abstractmethod
    def crear(
        self, asignacion: AsignacionAlojamiento, habitaciones_del_tipo: int
    ) -> AsignacionAlojamiento:
        """Asigna el id y guarda, de forma atómica.

        Lanza ``HabitacionesNoDisponiblesError`` si con esta asignación las
        habitaciones ocupadas del tipo superarían ``habitaciones_del_tipo``
        en alguna noche (protege contra dos solicitudes simultáneas).
        """
        raise NotImplementedError

    @abstractmethod
    def actualizar(
        self, asignacion: AsignacionAlojamiento, habitaciones_del_tipo: int | None
    ) -> AsignacionAlojamiento:
        """Reemplaza la asignación con el mismo id, de forma atómica (HU-40).

        Con ``habitaciones_del_tipo`` revisa la capacidad del alojamiento (sin
        contar la propia asignación) y lanza ``HabitacionesNoDisponiblesError``
        si no alcanza; con None (cancelación) no la revisa.
        """
        raise NotImplementedError

    @abstractmethod
    def listar_por_alojamiento(self, id_alojamiento: int) -> list[AsignacionAlojamiento]:
        raise NotImplementedError

    @abstractmethod
    def listar_por_paquete(self, id_paquete: int) -> list[AsignacionAlojamiento]:
        raise NotImplementedError


class DisponibilidadHotelService(ABC):
    """Puerto hacia Alojamiento: API_INT_DispoHotel.

    Equivale a GET /api/internal/alojamiento/dispo. Lanza cualquier excepción
    si Alojamiento no responde; el caso de uso la convierte en 503.
    """

    @abstractmethod
    def habitaciones_libres(
        self,
        id_alojamiento: int,
        tipo_habitacion: str,
        fecha_ingreso: date,
        fecha_salida: date,
    ) -> int:
        """Habitaciones del tipo libres todas las noches del rango."""
        raise NotImplementedError
