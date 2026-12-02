from abc import ABC, abstractmethod

from app.domain.entities.asignacion_conductor import AsignacionConductor


class AsignacionConductorRepository(ABC):
    @abstractmethod
    def registrar(self, asignacion: AsignacionConductor) -> AsignacionConductor:
        """Guarda la asignación de forma atómica (HU-22).

        - Si el vehículo ya tenía una asignación con el mismo rango, la
          reemplaza (nuevo conductor para la misma unidad y período).
        - Lanza ``ConductorNoDisponibleError`` si el conductor tiene otra
          asignación que se cruza.
        - Lanza ``VehiculoConOtroConductorError`` si otro conductor tiene el
          vehículo en parte del rango.
        """
        raise NotImplementedError

    @abstractmethod
    def listar_por_conductor(self, id_conductor: int) -> list[AsignacionConductor]:
        raise NotImplementedError

    @abstractmethod
    def listar_por_vehiculo(self, id_vehiculo: int) -> list[AsignacionConductor]:
        raise NotImplementedError
