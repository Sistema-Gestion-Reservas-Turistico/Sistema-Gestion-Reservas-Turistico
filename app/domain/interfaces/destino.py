from abc import ABC, abstractmethod

from app.domain.entities.destino import Destino


class DestinoRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_destino: int) -> Destino | None:
        raise NotImplementedError

    @abstractmethod
    def actualizar_coordenadas(
        self,
        id_destino: int,
        latitud: float,
        longitud: float,
    ) -> Destino:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, destino: Destino) -> Destino:
        raise NotImplementedError

    @abstractmethod
    def listar_activos(self) -> list[Destino]:
        """Destinos activos (HU-18); los inactivos no se muestran al cliente."""
        raise NotImplementedError

    @abstractmethod
    def listar_activos_con_coordenadas(self) -> list[Destino]:
        """Destinos activos con latitud y longitud registradas (HU-12)."""
        raise NotImplementedError

    @abstractmethod
    def crear(self, destino: Destino) -> Destino:
        """Asigna id_destino (y los id de los avisos) y guarda el destino.

        Lanza DestinoDuplicadoError si ya hay otro con el mismo nombre en el
        mismo municipio.
        """
        raise NotImplementedError

    @abstractmethod
    def actualizar(self, destino: Destino) -> Destino:
        """Reemplaza el destino con el mismo id_destino.

        Lanza DestinoNoEncontradoError si no existe y DestinoDuplicadoError
        si el nombre choca con otro destino del municipio.
        """
        raise NotImplementedError
