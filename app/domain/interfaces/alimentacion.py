from abc import ABC, abstractmethod

from app.domain.entities.alimentacion import Restaurante


class RestauranteRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_restaurante: int) -> Restaurante | None:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, restaurante: Restaurante) -> Restaurante:
        raise NotImplementedError


class DisponibilidadMenuService(ABC):
    """Puerto hacia Alimentación: API_INT_ValidaMenu.

    Equivale a GET /api/internal/alimentacion/dispo. Lanza cualquier
    excepción si Alimentación no responde; el caso de uso la convierte en 503.
    """

    @abstractmethod
    def tiene_menu_disponible(self, id_restaurante: int, tipo_alimentacion: str) -> bool:
        raise NotImplementedError
