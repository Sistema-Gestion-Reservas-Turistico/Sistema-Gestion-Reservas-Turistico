from abc import ABC, abstractmethod

from app.domain.entities.alimentacion import ItemMenu, Restaurante


class RestauranteRepository(ABC):
    @abstractmethod
    def obtener_por_id(self, id_restaurante: int) -> Restaurante | None:
        raise NotImplementedError

    @abstractmethod
    def crear_si_no_existe(self, restaurante: Restaurante) -> Restaurante:
        raise NotImplementedError

    def agregar_item(self, id_restaurante: int, item: ItemMenu) -> ItemMenu:
        """HU-41: asigna el id, ubica el ítem en la carta según ``orden`` y lo guarda.

        Revisa en el mismo paso que guarda: lanza
        ``RestauranteAliadoNoEncontradoError`` (inexistente o inactivo),
        ``ItemCartaDuplicadoError`` (mismo nombre y tipo) o
        ``ComponentesComboInvalidosError`` (componentes que no son del
        restaurante). Sin orden, o con uno mayor al tamaño de la carta, el
        ítem queda de último; los que estaban desde esa posición bajan un lugar.
        """
        raise NotImplementedError


class DisponibilidadMenuService(ABC):
    """Puerto hacia Alimentación: API_INT_ValidaMenu.

    Equivale a GET /api/internal/alimentacion/dispo. Lanza cualquier
    excepción si Alimentación no responde; el caso de uso la convierte en 503.
    """

    @abstractmethod
    def tiene_menu_disponible(self, id_restaurante: int, tipo_alimentacion: str) -> bool:
        raise NotImplementedError
