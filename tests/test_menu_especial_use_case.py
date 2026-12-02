from datetime import date

import pytest

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.entities.menu_especial import MenuEspecial, PrecioEspecialItem
from app.domain.exceptions.menu_especial import (
    DatosMenuEspecialInvalidosError,
    PersistenciaMenuEspecialError,
    RestauranteActivoNoEncontradoError,
    VigenciaCruzadaError,
)
from app.domain.models.menu_especial import ProgramarMenuEspecialCreate
from app.repositories.adapters.in_memory_menu_especial_repository import InMemoryMenuEspecialRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.use_cases.actualizar_estado_menus_especiales import ActualizarEstadoMenusEspecialesUseCase
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase
from app.services.use_cases.programar_menu_especial import ProgramarMenuEspecialUseCase


HOY = date(2026, 12, 1)
ITEMS = [{"id_item": 1024, "precio_especial": 32000}, {"id_item": 1031, "precio_especial": 15000}]


class Valores:
    def listar(self, _categoria):
        return []


@pytest.fixture
def restaurantes() -> InMemoryRestauranteRepository:
    repo = InMemoryRestauranteRepository()
    repo.crear_si_no_existe(Restaurante(12, "Central", menu=(
        ItemMenu("Trucha", "ALMUERZO", id_item=1024, precio=38000),
        ItemMenu("Ensalada", "ALMUERZO", id_item=1031, precio=18000),
        ItemMenu("Calentado", "DESAYUNO", id_item=1030, precio=15000),
    )))
    repo.crear_si_no_existe(Restaurante(13, "Cerrado", menu=(ItemMenu("X", "DESAYUNO", id_item=1300),), estado="INACTIVO"))
    repo.crear_si_no_existe(Restaurante(14, "Otro", menu=(ItemMenu("Bandeja", "ALMUERZO", id_item=1402, precio=32000),)))
    return repo


@pytest.fixture
def menus() -> InMemoryMenuEspecialRepository:
    return InMemoryMenuEspecialRepository()


def programar(restaurantes, menus, hoy=HOY, **cambios):
    datos = {
        "id_restaurante": 12,
        "nombre": "Menú de temporada alta",
        "fecha_inicio": "2026-12-15",
        "fecha_fin": "2027-01-10",
        "items": ITEMS,
        **cambios,
    }
    return ProgramarMenuEspecialUseCase(restaurantes, menus, lambda: hoy).ejecutar(ProgramarMenuEspecialCreate(**datos))


# ── Registro ────────────────────────────────────────────────────────────


def test_programa_el_menu_en_estado_programado(restaurantes, menus) -> None:
    data = programar(restaurantes, menus).data
    assert (data.id_menu_especial, data.total_items, data.estado) == (1, 2, "PROGRAMADO")
    assert (data.fecha_inicio, data.fecha_fin) == ("2026-12-15", "2027-01-10")


def test_si_empieza_hoy_queda_vigente(restaurantes, menus) -> None:
    assert programar(restaurantes, menus, fecha_inicio="2026-12-01").data.estado == "VIGENTE"


def test_un_solo_dia(restaurantes, menus) -> None:
    assert programar(restaurantes, menus, fecha_fin="2026-12-15").data.estado == "PROGRAMADO"


# ── Fechas ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"fecha_inicio": "2027-01-10", "fecha_fin": "2026-12-15"}, "La fecha de fin no puede ser anterior a la fecha de inicio"),
        ({"fecha_inicio": "2026-11-30"}, "La fecha de inicio no puede ser anterior a la fecha actual"),
        ({"fecha_inicio": None}, "Debe indicar la fecha de inicio"),
        ({"fecha_fin": ""}, "Debe indicar la fecha de fin"),
        ({"fecha_inicio": "15/12/2026"}, "La fecha_inicio debe tener el formato YYYY-MM-DD"),
        ({"fecha_fin": "2027-02-30"}, "La fecha_fin debe tener el formato YYYY-MM-DD"),
    ],
)
def test_fechas_invalidas(restaurantes, menus, cambios, mensaje) -> None:
    with pytest.raises(DatosMenuEspecialInvalidosError, match=mensaje):
        programar(restaurantes, menus, **cambios)


# ── Precios e ítems ─────────────────────────────────────────────────────


@pytest.mark.parametrize("precio", [0, -1, None, "32000", True])
def test_precio_especial_debe_ser_mayor_a_cero(restaurantes, menus, precio) -> None:
    with pytest.raises(DatosMenuEspecialInvalidosError, match="El precio especial del ítem 1024 debe ser un número mayor a 0"):
        programar(restaurantes, menus, items=[{"id_item": 1024, "precio_especial": precio}])


@pytest.mark.parametrize(
    ("items", "mensaje"),
    [
        (None, "Debe indicar al menos un ítem con precio especial"),
        ([], "Debe indicar al menos un ítem con precio especial"),
        ([{"precio_especial": 1000}], "Cada ítem debe indicar su id_item"),
        ([{"id_item": 0, "precio_especial": 1000}], "El id_item de cada ítem debe ser un entero positivo"),
        ([ITEMS[0], ITEMS[0]], "El ítem 1024 está repetido en el menú especial"),
        ([{"id_item": 1402, "precio_especial": 1000}], "El ítem 1402 no pertenece al restaurante 12"),
    ],
)
def test_items_invalidos(restaurantes, menus, items, mensaje) -> None:
    with pytest.raises(DatosMenuEspecialInvalidosError, match=mensaje):
        programar(restaurantes, menus, items=items)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_restaurante": None}, "Debe indicar el restaurante"),
        ({"id_restaurante": -2}, "El identificador del restaurante debe ser un entero positivo"),
        ({"nombre": "  "}, "Debe indicar el nombre del menú especial"),
        ({"nombre": "x" * 101}, "no puede superar 100 caracteres"),
    ],
)
def test_restaurante_y_nombre_invalidos(restaurantes, menus, cambios, mensaje) -> None:
    with pytest.raises(DatosMenuEspecialInvalidosError, match=mensaje):
        programar(restaurantes, menus, **cambios)


@pytest.mark.parametrize("id_restaurante", [9999, 13])
def test_restaurante_inexistente_o_inactivo(restaurantes, menus, id_restaurante) -> None:
    with pytest.raises(RestauranteActivoNoEncontradoError):
        programar(restaurantes, menus, id_restaurante=id_restaurante)


# ── Cruce de vigencias (409) ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("inicio", "fin"),
    [("2027-01-10", "2027-01-20"), ("2026-12-01", "2026-12-15"), ("2026-12-20", "2026-12-25"), ("2026-12-01", "2027-03-01")],
)
def test_vigencias_cruzadas_del_mismo_item(restaurantes, menus, inicio, fin) -> None:
    programar(restaurantes, menus)
    with pytest.raises(VigenciaCruzadaError, match="El ítem 1031 ya tiene un precio especial con vigencia cruzada en el menú especial 1"):
        programar(restaurantes, menus, fecha_inicio=inicio, fecha_fin=fin, items=[{"id_item": 1031, "precio_especial": 9000}])
    assert len(menus.listar_por_restaurante(12)) == 1


def test_fechas_contiguas_no_se_cruzan(restaurantes, menus) -> None:
    programar(restaurantes, menus)
    assert programar(restaurantes, menus, fecha_inicio="2027-01-11", fecha_fin="2027-01-31").data.id_menu_especial == 2


def test_otros_items_en_las_mismas_fechas_si_se_permiten(restaurantes, menus) -> None:
    programar(restaurantes, menus)
    assert programar(restaurantes, menus, items=[{"id_item": 1030, "precio_especial": 12000}]).data.estado == "PROGRAMADO"


def test_falla_de_base_de_datos(restaurantes) -> None:
    class Caido(InMemoryMenuEspecialRepository):
        def registrar(self, menu):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaMenuEspecialError, match="No fue posible programar el menú especial"):
        programar(restaurantes, Caido())


# ── Tarea programada y precio en la carta ───────────────────────────────


def test_tarea_cambia_programado_vigente_vencido(restaurantes, menus) -> None:
    programar(restaurantes, menus)

    def estado():
        return menus.listar_por_restaurante(12)[0].estado

    assert ActualizarEstadoMenusEspecialesUseCase(menus, lambda: date(2026, 12, 14)).ejecutar() == {}
    assert estado() == "PROGRAMADO"
    assert ActualizarEstadoMenusEspecialesUseCase(menus, lambda: date(2026, 12, 15)).ejecutar() == {"VIGENTE": 1}
    assert estado() == "VIGENTE"
    assert ActualizarEstadoMenusEspecialesUseCase(menus, lambda: date(2027, 1, 10)).ejecutar() == {}
    assert ActualizarEstadoMenusEspecialesUseCase(menus, lambda: date(2027, 1, 11)).ejecutar() == {"VENCIDO": 1}
    assert estado() == "VENCIDO"


def precios_en_carta(restaurantes, menus, hoy) -> dict[int, float]:
    carta = ConsultarMenuRestauranteUseCase(restaurantes, Valores(), menus, lambda: hoy).ejecutar(12)
    return {item.id_item: item.precio for item in carta.data.items}


def test_carta_muestra_precio_especial_solo_mientras_esta_vigente(restaurantes, menus) -> None:
    programar(restaurantes, menus)
    regular = {1024: 38000, 1031: 18000, 1030: 15000}

    assert precios_en_carta(restaurantes, menus, date(2026, 12, 14)) == regular
    assert precios_en_carta(restaurantes, menus, date(2026, 12, 15)) == {1024: 32000, 1031: 15000, 1030: 15000}
    assert precios_en_carta(restaurantes, menus, date(2027, 1, 10)) == {1024: 32000, 1031: 15000, 1030: 15000}
    assert precios_en_carta(restaurantes, menus, date(2027, 1, 11)) == regular


def test_carta_sin_repositorio_de_menus_usa_precio_regular(restaurantes) -> None:
    carta = ConsultarMenuRestauranteUseCase(restaurantes, Valores()).ejecutar(12)
    assert {i.id_item: i.precio for i in carta.data.items}[1024] == 38000


def test_entidad_estado_en() -> None:
    menu = MenuEspecial(1, 12, "M", date(2026, 12, 15), date(2027, 1, 10), (PrecioEspecialItem(1024, 1),))
    assert [menu.estado_en(d) for d in (date(2026, 12, 14), date(2026, 12, 15), date(2027, 1, 10), date(2027, 1, 11))] == [
        "PROGRAMADO", "VIGENTE", "VIGENTE", "VENCIDO",
    ]
