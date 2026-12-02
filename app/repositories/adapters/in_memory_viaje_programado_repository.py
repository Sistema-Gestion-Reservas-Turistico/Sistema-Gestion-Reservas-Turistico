from datetime import date
from threading import Lock

from app.domain.entities.viaje_programado import ViajeProgramado
from app.domain.interfaces.viaje_programado import ViajeProgramadoRepository


class InMemoryViajeProgramadoRepository(ViajeProgramadoRepository):
    def __init__(self) -> None:
        self._viajes: dict[tuple[int, date], ViajeProgramado] = {}
        self._lock = Lock()

    def obtener(self, id_ruta: int, fecha: date) -> ViajeProgramado | None:
        with self._lock:
            return self._viajes.get((id_ruta, fecha))

    def crear_si_no_existe(self, viaje: ViajeProgramado) -> None:
        with self._lock:
            self._viajes.setdefault((viaje.id_ruta, viaje.fecha), viaje)
