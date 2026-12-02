from dataclasses import replace
from datetime import date
from threading import Lock

from app.domain.entities.menu_especial import MenuEspecial
from app.domain.exceptions.menu_especial import VigenciaCruzadaError
from app.domain.interfaces.menu_especial import MenuEspecialRepository


class InMemoryMenuEspecialRepository(MenuEspecialRepository):
    def __init__(self) -> None:
        self._menus: dict[int, MenuEspecial] = {}
        self._siguiente_id = 1
        self._lock = Lock()

    def registrar(self, menu: MenuEspecial) -> MenuEspecial:
        with self._lock:
            # Revisar y guardar bajo el mismo lock: dos solicitudes
            # simultáneas no pueden dejar el mismo ítem con vigencias cruzadas.
            ids_nuevos = {item.id_item for item in menu.items}
            for existente in sorted(self._menus.values(), key=lambda m: m.id_menu_especial):
                if existente.id_restaurante != menu.id_restaurante:
                    continue
                if not existente.se_cruza_con(menu.fecha_inicio, menu.fecha_fin):
                    continue
                for item in existente.items:
                    if item.id_item in ids_nuevos:
                        raise VigenciaCruzadaError(item.id_item, existente.id_menu_especial)
            registrado = replace(menu, id_menu_especial=self._siguiente_id)
            self._menus[registrado.id_menu_especial] = registrado
            self._siguiente_id += 1
            return registrado

    def listar_por_restaurante(self, id_restaurante: int) -> list[MenuEspecial]:
        with self._lock:
            return [m for m in self._menus.values() if m.id_restaurante == id_restaurante]

    def actualizar_estados(self, hoy: date) -> dict[str, int]:
        cambios: dict[str, int] = {}
        with self._lock:
            for id_menu, menu in self._menus.items():
                nuevo = menu.estado_en(hoy)
                if nuevo != menu.estado:
                    self._menus[id_menu] = replace(menu, estado=nuevo)
                    cambios[nuevo] = cambios.get(nuevo, 0) + 1
        return cambios
