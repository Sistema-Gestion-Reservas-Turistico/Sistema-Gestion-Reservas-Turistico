from abc import ABC, abstractmethod

from app.domain.entities.paquete_turistico import PaqueteTuristico


class PaqueteTuristicoRepository(ABC):
    @abstractmethod
    def crear(self, paquete: PaqueteTuristico) -> PaqueteTuristico:
        """Guarda el paquete y lo devuelve con su id asignado.

        Lanza ``PaqueteDuplicadoError`` si ya existe otro paquete con el
        mismo nombre y las mismas fechas.
        """
        raise NotImplementedError

    @abstractmethod
    def obtener_por_id(self, id_paquete: int) -> PaqueteTuristico | None:
        raise NotImplementedError
