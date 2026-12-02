from abc import ABC, abstractmethod
from collections.abc import Iterable

from app.domain.entities.huesped import CargoHuesped, Huesped


class HuespedRepository(ABC):
    """Huéspedes y los cargos de su estado de cuenta."""

    @abstractmethod
    def obtener(self, id_huesped: int) -> Huesped | None:
        raise NotImplementedError

    @abstractmethod
    def registrar_cargo(self, cargo: CargoHuesped) -> tuple[CargoHuesped, int]:
        """Asigna el id, guarda el cargo y devuelve el total del huésped.

        Revisa el estado de cuenta en el mismo paso que guarda: lanza
        ``EstadoCuentaCerradoError`` si está cerrado.
        """
        raise NotImplementedError

    @abstractmethod
    def listar_cargos(self, id_huesped: int) -> list[CargoHuesped]:
        raise NotImplementedError

    def crear_si_no_existe(self, huesped: Huesped, cargos: Iterable[CargoHuesped] = ()) -> None:
        """Para datos de demostración y pruebas."""
        raise NotImplementedError
