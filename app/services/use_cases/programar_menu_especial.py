"""HU-44: el administrador programa un menú especial con precios por
temporada; la tarea programada (TEC-08) lo activa y lo vence sola."""

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any

from app.domain.entities.menu_especial import MenuEspecial, PrecioEspecialItem
from app.domain.exceptions.menu_especial import (
    DatosMenuEspecialInvalidosError,
    PersistenciaMenuEspecialError,
    RestauranteActivoNoEncontradoError,
    VigenciaCruzadaError,
)
from app.domain.interfaces.alimentacion import RestauranteRepository
from app.domain.interfaces.menu_especial import MenuEspecialRepository
from app.domain.models.menu_especial import (
    MENSAJE_MENU_ESPECIAL_PROGRAMADO,
    MenuEspecialData,
    MenuEspecialResponse,
    ProgramarMenuEspecialCreate,
)
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia


LONGITUD_MAXIMA_NOMBRE = 100
_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ProgramarMenuEspecialUseCase:
    def __init__(
        self,
        restaurantes: RestauranteRepository,
        menus: MenuEspecialRepository,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._restaurantes = restaurantes
        self._menus = menus
        self._hoy = hoy

    def ejecutar(self, datos: ProgramarMenuEspecialCreate) -> MenuEspecialResponse:
        hoy = self._hoy()
        # 1. Formato, fechas y precios (400).
        id_restaurante = _entero_positivo(
            datos.id_restaurante,
            "Debe indicar el restaurante",
            "El identificador del restaurante debe ser un entero positivo",
        )
        nombre = _validar_nombre(datos.nombre)
        inicio = _fecha(datos.fecha_inicio, "fecha_inicio", "Debe indicar la fecha de inicio")
        fin = _fecha(datos.fecha_fin, "fecha_fin", "Debe indicar la fecha de fin")
        if inicio < hoy:
            raise DatosMenuEspecialInvalidosError("La fecha de inicio no puede ser anterior a la fecha actual")
        if fin < inicio:
            raise DatosMenuEspecialInvalidosError("La fecha de fin no puede ser anterior a la fecha de inicio")
        items = _validar_items(datos.items)

        try:
            # 2. Restaurante activo (404) e ítems de su carta (400).
            restaurante = self._restaurantes.obtener_por_id(id_restaurante)
            if restaurante is None or not restaurante.activo:
                raise RestauranteActivoNoEncontradoError()
            propios = {item.id_item for item in restaurante.menu}
            for item in items:
                if item.id_item not in propios:
                    raise DatosMenuEspecialInvalidosError(
                        f"El ítem {item.id_item} no pertenece al restaurante {id_restaurante}"
                    )

            # 3. Registro sin vigencias cruzadas por ítem (409).
            nuevo = MenuEspecial(
                id_menu_especial=0,
                id_restaurante=id_restaurante,
                nombre=nombre,
                fecha_inicio=inicio,
                fecha_fin=fin,
                items=items,
            )
            # PROGRAMADO; VIGENTE si empieza hoy, para no esperar a la tarea.
            menu = self._menus.registrar(replace(nuevo, estado=nuevo.estado_en(hoy)))
        except (RestauranteActivoNoEncontradoError, DatosMenuEspecialInvalidosError, VigenciaCruzadaError):
            raise
        except Exception as error:
            raise PersistenciaMenuEspecialError() from error

        return MenuEspecialResponse(
            mensaje=MENSAJE_MENU_ESPECIAL_PROGRAMADO,
            data=MenuEspecialData(
                id_menu_especial=menu.id_menu_especial,
                id_restaurante=menu.id_restaurante,
                nombre=menu.nombre,
                fecha_inicio=menu.fecha_inicio.isoformat(),
                fecha_fin=menu.fecha_fin.isoformat(),
                total_items=len(menu.items),
                estado=menu.estado,
            ),
        )


def _entero_positivo(valor: Any, mensaje_falta: str, mensaje_invalido: str) -> int:
    if valor is None:
        raise DatosMenuEspecialInvalidosError(mensaje_falta)
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosMenuEspecialInvalidosError(mensaje_invalido)
    return valor


def _validar_nombre(nombre: Any) -> str:
    if nombre is not None and not isinstance(nombre, str):
        raise DatosMenuEspecialInvalidosError("El nombre del menú especial debe ser texto")
    texto = " ".join(nombre.split()) if nombre else ""
    if not texto:
        raise DatosMenuEspecialInvalidosError("Debe indicar el nombre del menú especial")
    if len(texto) > LONGITUD_MAXIMA_NOMBRE:
        raise DatosMenuEspecialInvalidosError(
            f"El nombre del menú especial no puede superar {LONGITUD_MAXIMA_NOMBRE} caracteres"
        )
    return texto


def _fecha(valor: Any, campo: str, mensaje_falta: str) -> date:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise DatosMenuEspecialInvalidosError(mensaje_falta)
    texto = valor.strip() if isinstance(valor, str) else ""
    try:
        if not _FORMATO_FECHA.match(texto):
            raise ValueError(texto)
        return date.fromisoformat(texto)
    except ValueError as error:
        raise DatosMenuEspecialInvalidosError(f"La {campo} debe tener el formato YYYY-MM-DD") from error


def _validar_items(items: Any) -> tuple[PrecioEspecialItem, ...]:
    if not isinstance(items, list) or not items:
        raise DatosMenuEspecialInvalidosError("Debe indicar al menos un ítem con precio especial")
    validados: list[PrecioEspecialItem] = []
    vistos: set[int] = set()
    for item in items:
        item = item if isinstance(item, dict) else {}
        id_item = _entero_positivo(
            item.get("id_item"),
            "Cada ítem debe indicar su id_item",
            "El id_item de cada ítem debe ser un entero positivo",
        )
        precio = item.get("precio_especial")
        if isinstance(precio, bool) or not isinstance(precio, (int, float)) or not precio > 0:
            raise DatosMenuEspecialInvalidosError(
                f"El precio especial del ítem {id_item} debe ser un número mayor a 0"
            )
        if id_item in vistos:
            raise DatosMenuEspecialInvalidosError(f"El ítem {id_item} está repetido en el menú especial")
        vistos.add(id_item)
        validados.append(PrecioEspecialItem(id_item, precio))
    return tuple(validados)
