from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities.menu_especial import MenuEspecial


class MenuEspecialRepository(ABC):
    @abstractmethod
    def registrar(self, menu: MenuEspecial) -> MenuEspecial:
        """Asigna el id y guarda, de forma atómica.

        Lanza ``VigenciaCruzadaError`` si alguno de sus ítems ya tiene un
        precio especial en otro menú cuyas fechas se cruzan.
        """
        raise NotImplementedError

    @abstractmethod
    def listar_por_restaurante(self, id_restaurante: int) -> list[MenuEspecial]:
        raise NotImplementedError

    @abstractmethod
    def actualizar_estados(self, hoy: date) -> dict[str, int]:
        """Pasa cada menú al estado que le toca según las fechas.

        Devuelve cuántos menús cambiaron a cada estado.
        """
        raise NotImplementedError
