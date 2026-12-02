from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.viaje_programado import ViajeProgramado


class ViajeProgramadoRepository(ABC):
    @abstractmethod
    def obtener(self, id_ruta: int, fecha: date) -> ViajeProgramado | None:
        raise NotImplementedError

    def crear_si_no_existe(self, viaje: ViajeProgramado) -> None:
        """Para datos de demostración y pruebas."""
        raise NotImplementedError
