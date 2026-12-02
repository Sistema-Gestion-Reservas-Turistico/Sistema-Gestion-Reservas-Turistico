from dataclasses import replace
from threading import Lock

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.exceptions.item_carta import (
    ComponentesComboInvalidosError,
    ItemCartaDuplicadoError,
    RestauranteAliadoNoEncontradoError,
)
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

    def agregar_item(self, id_restaurante: int, item: ItemMenu) -> ItemMenu:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: dos registros simultáneos
            # no pueden crear el mismo ítem dos veces ni repetir un id.
            restaurante = self._restaurantes.get(id_restaurante)
            if restaurante is None or not restaurante.activo:
                raise RestauranteAliadoNoEncontradoError()
            if any(i.mismo_nombre_y_tipo(item.nombre, item.tipo_item) for i in restaurante.menu):
                raise ItemCartaDuplicadoError()
            propios = {i.id_item for i in restaurante.menu}
            faltantes = [c for c in item.componentes if c not in propios]
            if faltantes:
                raise ComponentesComboInvalidosError(faltantes)

            # El id es único entre todos los restaurantes: los pedidos y los
            # menús especiales identifican el ítem solo por su id.
            ultimo_id = max((i.id_item for r in self._restaurantes.values() for i in r.menu), default=0)
            posiciones = [i.orden for i in restaurante.menu if i.orden > 0]
            ultima = max(posiciones, default=0)
            orden = item.orden if 0 < item.orden <= ultima else ultima + 1
            registrado = replace(item, id_item=ultimo_id + 1, orden=orden)
            menu = tuple(
                replace(i, orden=i.orden + 1) if i.orden >= orden else i for i in restaurante.menu
            ) + (registrado,)
            self._restaurantes[id_restaurante] = replace(restaurante, menu=menu)
            return registrado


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
