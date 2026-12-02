from abc import ABC, abstractmethod

from app.domain.entities.tour import Tour


class TourRepository(ABC):
    """Tours de los guías y las habitaciones asignadas a su grupo (HU-36)."""

    @abstractmethod
    def obtener(self, id_tour: int) -> Tour | None:
        raise NotImplementedError

    def crear_si_no_existe(self, tour: Tour) -> None:
        """Para datos de demostración y pruebas."""
        raise NotImplementedError
