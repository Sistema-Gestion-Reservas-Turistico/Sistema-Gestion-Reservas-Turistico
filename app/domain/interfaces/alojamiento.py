from abc import ABC, abstractmethod

from app.domain.entities.alojamiento import Alojamiento


class AlojamientoRepository(ABC):
    @abstractmethod
    def crear(self, alojamiento: Alojamiento) -> Alojamiento:
        """Asigna el id y guarda.

        Lanza ``AlojamientoDuplicadoError`` si ya hay uno con el mismo nombre
        en el municipio.
        """
        raise NotImplementedError

    @abstractmethod
    def actualizar(self, alojamiento: Alojamiento) -> Alojamiento:
        """Reemplaza los datos conservando el id.

        Lanza ``AlojamientoNoEncontradoError`` o ``AlojamientoDuplicadoError``.
        """
        raise NotImplementedError

    @abstractmethod
    def obtener_por_id(self, id_alojamiento: int) -> Alojamiento | None:
        raise NotImplementedError
