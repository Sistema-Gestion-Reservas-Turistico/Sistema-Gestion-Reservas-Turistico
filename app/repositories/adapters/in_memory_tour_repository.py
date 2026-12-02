from threading import Lock

from app.domain.entities.tour import Tour
from app.domain.interfaces.tour import TourRepository


class InMemoryTourRepository(TourRepository):
    def __init__(self) -> None:
        self._tours: dict[int, Tour] = {}
        self._lock = Lock()

    def obtener(self, id_tour: int) -> Tour | None:
        with self._lock:
            return self._tours.get(id_tour)

    def crear_si_no_existe(self, tour: Tour) -> None:
        with self._lock:
            self._tours.setdefault(tour.id_tour, tour)
