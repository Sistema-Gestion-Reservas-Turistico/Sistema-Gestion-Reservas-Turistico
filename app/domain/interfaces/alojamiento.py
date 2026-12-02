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

    def listar_activos(self) -> list[Alojamiento]:
        """Alojamientos visibles en el catálogo (HU-32).

        No es abstracto para no obligar a implementarlo a los adaptadores
        que no listan (los dobles de prueba de HU-48 y HU-50).
        """
        raise NotImplementedError

    def crear_si_no_existe(self, alojamiento: Alojamiento) -> Alojamiento:
        """Guarda con el id dado si está libre (datos de demostración).

        No es abstracto para no obligar a implementarlo a los adaptadores
        que no siembran datos.
        """
        raise NotImplementedError
