from abc import ABC, abstractmethod
from decimal import Decimal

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

    @abstractmethod
    def publicar(self, id_paquete: int, precio: Decimal) -> PaqueteTuristico:
        """Pasa el paquete de BORRADOR a PUBLICADO con su precio, de forma atómica.

        Lanza ``PaqueteNoEncontradoError`` o ``PaqueteYaPublicadoError`` (si
        otra solicitud lo publicó primero).
        """
        raise NotImplementedError

    @abstractmethod
    def listar(self) -> list[PaqueteTuristico]:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, paquete: PaqueteTuristico) -> PaqueteTuristico:
        """Guarda el paquete con su propio id si ese id está libre."""
        raise NotImplementedError
