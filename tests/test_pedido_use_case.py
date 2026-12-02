from datetime import date

import pytest

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.entities.menu_especial import MenuEspecial, PrecioEspecialItem
from app.domain.entities.reserva import ESTADO_CANCELADA, Reserva
from app.domain.exceptions.menu_especial import RestauranteActivoNoEncontradoError
from app.domain.exceptions.pedido import (
    DatosPedidoInvalidosError,
    ItemNoDisponibleError,
    PedidoNoEncontradoError,
    PedidoNoModificableError,
    PersistenciaPedidoError,
    ReservaPedidoCanceladaError,
    ReservaPedidoNoEncontradaError,
)
from app.domain.models.pedido import RegistrarPedidoCreate
from app.repositories.adapters.in_memory_menu_especial_repository import InMemoryMenuEspecialRepository
from app.repositories.adapters.in_memory_pedido_repository import InMemoryPedidoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.use_cases.registrar_pedido import ConfirmarPedidoUseCase, RegistrarPedidoUseCase


CLIENTE = 1
HOY = date(2026, 12, 20)


class Repos:
    def __init__(self) -> None:
        self.restaurantes = InMemoryRestauranteRepository()
        self.restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
            ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000),
            ItemMenu("Ensalada de quinua", "ALMUERZO", estado="PAUSADO", id_item=1031, precio=18000),
            ItemMenu("Calentado", "DESAYUNO", id_item=1030, precio=15000.5),
            ItemMenu("Desayuno continental", "DESAYUNO", estado="AGOTADO", id_item=1033, precio=19000),
        )))
        self.restaurantes.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
        self.restaurantes.crear_si_no_existe(Restaurante(14, "Otro", menu=(ItemMenu("Arepa", "DESAYUNO", id_item=1402, precio=9000),)))
        self.menus = InMemoryMenuEspecialRepository()
        self.reservas = InMemoryReservaRepository()
        self.reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301))
        self.reservas.crear_si_no_existe(Reserva(9003, CLIENTE, 301, estado_reserva=ESTADO_CANCELADA))
        self.reservas.crear_si_no_existe(Reserva(9100, 99, 301))
        self.pedidos = InMemoryPedidoRepository()

    def registrar(self, id_restaurante=12, items=None, id_reserva=None, cliente=CLIENTE):
        caso = RegistrarPedidoUseCase(self.restaurantes, self.menus, self.reservas, self.pedidos, lambda: HOY)
        items = [{"id_item": 1024, "cantidad": 2}] if items is None else items
        return caso.ejecutar(cliente, RegistrarPedidoCreate(id_restaurante, items, id_reserva))

    def confirmar(self, id_pedido=1, cliente=CLIENTE):
        return ConfirmarPedidoUseCase(self.pedidos, self.restaurantes).ejecutar(id_pedido, cliente)


@pytest.fixture
def repos() -> Repos:
    return Repos()


# ── Total con y sin precio especial ─────────────────────────────────────


def test_crea_en_borrador_con_el_total(repos) -> None:
    respuesta = repos.registrar()
    data = respuesta.data
    assert respuesta.mensaje == "Pedido creado exitosamente en estado borrador"
    assert (data.id_pedido, data.estado, data.total) == (1, "BORRADOR", 64000)
    assert [(i.id_item, i.nombre, i.cantidad, i.precio_unitario) for i in data.items] == [(1024, "Bandeja paisa", 2, 32000)]


def test_total_de_varios_items_con_decimales(repos) -> None:
    data = repos.registrar(items=[{"id_item": 1024, "cantidad": 1}, {"id_item": 1030, "cantidad": 2}]).data
    assert data.total == 62001
    assert [i.precio_unitario for i in data.items] == [32000, 15000.5]


def test_usa_el_precio_especial_vigente(repos) -> None:
    repos.menus.registrar(MenuEspecial(0, 12, "Temporada", date(2026, 12, 15), date(2027, 1, 10), (PrecioEspecialItem(1024, 28000),)))
    data = repos.registrar().data
    assert (data.items[0].precio_unitario, data.total) == (28000, 56000)


@pytest.mark.parametrize("inicio, fin", [(date(2026, 12, 21), date(2027, 1, 10)), (date(2026, 12, 1), date(2026, 12, 19))])
def test_precio_especial_programado_o_vencido_no_aplica(repos, inicio, fin) -> None:
    repos.menus.registrar(MenuEspecial(0, 12, "Temporada", inicio, fin, (PrecioEspecialItem(1024, 28000),)))
    assert repos.registrar().data.total == 64000


def test_precio_especial_de_otro_restaurante_no_aplica(repos) -> None:
    repos.menus.registrar(MenuEspecial(0, 14, "Otro", date(2026, 12, 1), date(2027, 1, 1), (PrecioEspecialItem(1024, 1),)))
    assert repos.registrar().data.total == 64000


# ── Validez de los ítems ────────────────────────────────────────────────


@pytest.mark.parametrize(("id_item", "estado"), [(1031, "PAUSADO"), (1033, "AGOTADO")])
def test_item_no_disponible(repos, id_item, estado) -> None:
    with pytest.raises(ItemNoDisponibleError, match=f"Uno de los ítems seleccionados no está disponible: el ítem {id_item} está {estado}"):
        repos.registrar(items=[{"id_item": 1024, "cantidad": 1}, {"id_item": id_item, "cantidad": 1}])
    assert repos.pedidos.obtener(1) is None


@pytest.mark.parametrize(
    ("items", "mensaje"),
    [
        ({}, "El pedido debe incluir al menos un ítem con cantidad mayor a 0"),
        ([], "El pedido debe incluir al menos un ítem con cantidad mayor a 0"),
        ("1024", "El pedido debe incluir al menos un ítem con cantidad mayor a 0"),
        ([{"id_item": 1024, "cantidad": 0}], "La cantidad del ítem 1024 debe ser un entero mayor a 0"),
        ([{"id_item": 1024, "cantidad": -1}], "La cantidad del ítem 1024 debe ser un entero mayor a 0"),
        ([{"id_item": 1024, "cantidad": 1.5}], "La cantidad del ítem 1024 debe ser un entero mayor a 0"),
        ([{"id_item": 1024}], "La cantidad del ítem 1024 debe ser un entero mayor a 0"),
        ([{"cantidad": 1}], "Cada ítem debe indicar su id_item"),
        ([{"id_item": 0, "cantidad": 1}], "El id_item de cada ítem debe ser un entero positivo"),
        ([{"id_item": 1024, "cantidad": 1}, {"id_item": 1024, "cantidad": 2}], "El ítem 1024 está repetido en el pedido"),
        ([{"id_item": 1402, "cantidad": 1}], "El ítem 1402 no pertenece al restaurante 12"),
    ],
)
def test_items_invalidos(repos, items, mensaje) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match=mensaje):
        repos.registrar(items=items)


@pytest.mark.parametrize(("id_restaurante", "mensaje"), [(None, "Debe indicar el restaurante"), (-1, "entero positivo")])
def test_restaurante_invalido(repos, id_restaurante, mensaje) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match=mensaje):
        repos.registrar(id_restaurante=id_restaurante)


@pytest.mark.parametrize("id_restaurante", [9999, 13])
def test_restaurante_inexistente_o_inactivo(repos, id_restaurante) -> None:
    with pytest.raises(RestauranteActivoNoEncontradoError):
        repos.registrar(id_restaurante=id_restaurante)


# ── Reserva opcional ────────────────────────────────────────────────────


def test_con_reserva_del_cliente(repos) -> None:
    repos.registrar(id_reserva=9001)
    assert repos.pedidos.obtener(1).id_reserva == 9001


@pytest.mark.parametrize("id_reserva", [9999, 9100])
def test_reserva_inexistente_o_ajena(repos, id_reserva) -> None:
    with pytest.raises(ReservaPedidoNoEncontradaError):
        repos.registrar(id_reserva=id_reserva)


def test_reserva_cancelada(repos) -> None:
    with pytest.raises(ReservaPedidoCanceladaError):
        repos.registrar(id_reserva=9003)


def test_falla_de_base_de_datos(repos) -> None:
    class Caido(InMemoryPedidoRepository):
        def registrar(self, pedido):
            raise ConnectionError("BD no disponible")

    repos.pedidos = Caido()
    with pytest.raises(PersistenciaPedidoError, match="No fue posible registrar el pedido"):
        repos.registrar()


# ── Estados BORRADOR y CONFIRMADO ───────────────────────────────────────


def test_confirmar_pasa_a_confirmado(repos) -> None:
    repos.registrar()
    assert repos.pedidos.obtener(1).admite_cambios
    respuesta = repos.confirmar()
    assert (respuesta.mensaje, respuesta.data.estado, respuesta.data.total) == ("Pedido confirmado exitosamente", "CONFIRMADO", 64000)
    assert not repos.pedidos.obtener(1).admite_cambios


def test_no_se_confirma_dos_veces(repos) -> None:
    repos.registrar()
    repos.confirmar()
    with pytest.raises(PedidoNoModificableError, match="El pedido ya fue confirmado y no admite cambios"):
        repos.confirmar()


@pytest.mark.parametrize(("id_pedido", "cliente"), [(99, CLIENTE), (1, 77)])
def test_confirmar_pedido_inexistente_o_ajeno(repos, id_pedido, cliente) -> None:
    repos.registrar()
    with pytest.raises(PedidoNoEncontradoError):
        repos.confirmar(id_pedido, cliente)


def test_confirmar_id_invalido(repos) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match="El identificador del pedido no es válido"):
        repos.confirmar("abc")


def test_no_confirma_si_un_item_se_pauso_despues(repos) -> None:
    repos.registrar()
    pausado = InMemoryRestauranteRepository()
    pausado.crear_si_no_existe(Restaurante(12, "Central", menu=(ItemMenu("Bandeja paisa", "ALMUERZO", estado="PAUSADO", id_item=1024),)))
    with pytest.raises(ItemNoDisponibleError):
        ConfirmarPedidoUseCase(repos.pedidos, pausado).ejecutar(1, CLIENTE)
    assert repos.pedidos.obtener(1).estado == "BORRADOR"


def test_falla_de_base_de_datos_al_confirmar(repos) -> None:
    repos.registrar()

    class Caido(InMemoryPedidoRepository):
        def obtener(self, id_pedido):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaPedidoError, match="No fue posible confirmar el pedido"):
        ConfirmarPedidoUseCase(Caido(), repos.restaurantes).ejecutar(1, CLIENTE)
