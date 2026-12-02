from threading import Lock

from app.domain.entities.alimentacion import Restaurante
from app.domain.interfaces.alimentacion import DisponibilidadMenuService, RestauranteRepository


class InMemoryRestauranteRepository(RestauranteRepository):
    def __init__(self) -> None:
        self._restaurantes: dict[int, Restaurante] = {}
        self._lock = Lock()

    def obtener_por_id(self, id_restaurante: int) -> Restaurante | None:
        with self._lock:
            return self._restaurantes.get(id_restaurante)

    def crear_si_no_existe(self, restaurante: Restaurante) -> Restaurante:
        with self._lock:
            return self._restaurantes.setdefault(restaurante.id_restaurante, restaurante)


class DisponibilidadMenuInterna(DisponibilidadMenuService):
    """Adaptador de API_INT_ValidaMenu dentro del mismo backend.

    Mientras Alimentación no sea un servicio aparte, se revisa el menú del
    restaurante guardado. Si se separa, basta con otro adaptador que llame a
    GET /api/internal/alimentacion/dispo.
    """

    def __init__(self, restaurantes: RestauranteRepository) -> None:
        self._restaurantes = restaurantes

    def tiene_menu_disponible(self, id_restaurante: int, tipo_alimentacion: str) -> bool:
        restaurante = self._restaurantes.obtener_por_id(id_restaurante)
        return restaurante is not None and restaurante.tiene_disponible(tipo_alimentacion)
