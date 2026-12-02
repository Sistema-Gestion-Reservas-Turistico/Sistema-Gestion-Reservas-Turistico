import pytest

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.entities.pedido import ItemPedido, Pedido
from app.domain.exceptions.pedido import (
    DatosPedidoInvalidosError,
    PedidoNoEncontradoError,
    PedidoNoModificableError,
    PersistenciaPedidoError,
)
from app.domain.models.preferencias_pedido import RegistrarPreferenciasCreate
from app.repositories.adapters.in_memory_pedido_repository import InMemoryPedidoRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.use_cases.registrar_preferencias_pedido import RegistrarPreferenciasPedidoUseCase


CLIENTE = 1


class Repos:
    def __init__(self) -> None:
        self.restaurantes = InMemoryRestauranteRepository()
        self.restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
            ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000, alergenos=("HUEVO",),
                     ingredientes=("Frijoles", "Chicharrón", "Huevo")),
            ItemMenu("Ensalada de quinua", "ALMUERZO", id_item=1031, precio=18000, alergenos=("MANÍ",),
                     ingredientes=("Quinua", "Maní")),
        ), adicionales=("Aguacate", "Queso")))
        self.pedidos = InMemoryPedidoRepository()
        self.pedidos.registrar(Pedido(0, CLIENTE, 12, (
            ItemPedido(1024, "Bandeja paisa", 2, 32000),
            ItemPedido(1031, "Ensalada de quinua", 1, 18000),
        )))

    def registrar(self, id_pedido=1, cliente=CLIENTE, id_item=1024, excluidos=("Chicharrón",),
                  agregados=("Aguacate",), alergias=None):
        datos = RegistrarPreferenciasCreate(
            id_item,
            None if excluidos is None else list(excluidos),
            None if agregados is None else list(agregados),
            alergias,
        )
        return RegistrarPreferenciasPedidoUseCase(self.pedidos, self.restaurantes).ejecutar(id_pedido, cliente, datos)


@pytest.fixture
def repos() -> Repos:
    return Repos()


# ── Registro ────────────────────────────────────────────────────────────


def test_registra_las_preferencias(repos) -> None:
    respuesta = repos.registrar(alergias=["MANI"])
    data = respuesta.data
    assert respuesta.mensaje == "Preferencias del pedido registradas exitosamente"
    assert (data.id_pedido, data.id_item, data.estado_pedido) == (1, 1024, "BORRADOR")
    assert (data.ingredientes_excluidos, data.ingredientes_agregados, data.alergias, data.advertencias) == (
        ["Chicharrón"], ["Aguacate"], ["MANI"], [],
    )
    guardado = repos.pedidos.obtener(1).items[0]
    assert (guardado.ingredientes_excluidos, guardado.ingredientes_agregados, guardado.alergias) == (
        ("Chicharrón",), ("Aguacate",), ("MANI",),
    )
    assert repos.pedidos.obtener(1).items[1].ingredientes_excluidos == ()  # el otro platillo no cambia


def test_compara_sin_tildes_ni_mayusculas_y_devuelve_el_nombre_de_la_carta(repos) -> None:
    data = repos.registrar(excluidos=["  chicharron "], agregados=["AGUACATE", "aguacate"]).data
    assert (data.ingredientes_excluidos, data.ingredientes_agregados) == (["Chicharrón"], ["Aguacate"])


def test_listas_omitidas_son_vacias_y_reemplazan_lo_anterior(repos) -> None:
    repos.registrar()
    data = repos.registrar(excluidos=None, agregados=None).data
    assert (data.ingredientes_excluidos, data.ingredientes_agregados, data.alergias) == ([], [], [])
    assert repos.pedidos.obtener(1).items[0].ingredientes_excluidos == ()


# ── Reglas de ingredientes ──────────────────────────────────────────────


def test_excluir_ingrediente_que_no_es_del_platillo(repos) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match="El ingrediente a excluir no pertenece al platillo seleccionado: Langosta"):
        repos.registrar(excluidos=["Langosta"])
    assert repos.pedidos.obtener(1).items[0].ingredientes_excluidos == ()


def test_excluir_ingrediente_de_otro_platillo(repos) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match="no pertenece al platillo seleccionado: Quinua"):
        repos.registrar(excluidos=["Quinua"])


def test_agregar_algo_que_no_es_adicional(repos) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match="El ingrediente a agregar no está definido como adicional en la carta: Trufa"):
        repos.registrar(agregados=["Trufa"])


def test_adicionales_propios_del_platillo_registrados_en_hu41(repos) -> None:
    repos.restaurantes = InMemoryRestauranteRepository()
    repos.restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
        ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, ingredientes=("Chicharrón",),
                 ingredientes_adicionales=("Trufa",)),
        ItemMenu("Ensalada de quinua", "ALMUERZO", id_item=1031, ingredientes_adicionales=("Pollo",)),
    ), adicionales=("Aguacate",)))

    assert repos.registrar(agregados=["Trufa", "Aguacate"]).data.ingredientes_agregados == ["Trufa", "Aguacate"]
    with pytest.raises(DatosPedidoInvalidosError, match="no está definido como adicional en la carta: Pollo"):
        repos.registrar(agregados=["Pollo"])  # es adicional de otro platillo


def test_no_se_excluye_y_agrega_lo_mismo(repos) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match="no puede excluirse y agregarse a la vez: Chicharrón"):
        repos.registrar(excluidos=["Chicharrón"], agregados=["chicharrón"])


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_item": None}, "Debe indicar el platillo del pedido"),
        ({"id_item": 0}, "El id_item debe ser un entero positivo"),
        ({"id_item": 1029}, "El platillo 1029 no hace parte del pedido"),
        ({"excluidos": ["Chicharrón", " "]}, "no puede tener textos vacíos"),
        ({"alergias": "MANI"}, "El campo alergias debe ser una lista de textos"),
        ({"agregados": ["x" * 51]}, "máximo 50 caracteres"),
    ],
)
def test_datos_invalidos(repos, cambios, mensaje) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match=mensaje):
        repos.registrar(**cambios)


# ── Advertencia por alergias ────────────────────────────────────────────


def test_advierte_si_una_alergia_coincide_con_un_alergeno(repos) -> None:
    data = repos.registrar(alergias=["huevo", "MANI"]).data
    assert data.alergias == ["HUEVO", "MANI"]
    assert data.advertencias == ["El platillo Bandeja paisa contiene HUEVO, declarado como alergia"]


def test_alergia_con_tilde_coincide(repos) -> None:
    data = repos.registrar(id_item=1031, excluidos=["Maní"], agregados=[], alergias=["mani"]).data
    assert data.advertencias == ["El platillo Ensalada de quinua contiene MANI, declarado como alergia"]


# ── Pedido: dueño y estado BORRADOR ─────────────────────────────────────


@pytest.mark.parametrize(("id_pedido", "cliente"), [(9999, CLIENTE), (1, 77)])
def test_pedido_inexistente_o_ajeno(repos, id_pedido, cliente) -> None:
    with pytest.raises(PedidoNoEncontradoError, match="No existe el pedido indicado para el cliente autenticado"):
        repos.registrar(id_pedido, cliente)


def test_pedido_confirmado(repos) -> None:
    repos.pedidos.confirmar(1)
    with pytest.raises(PedidoNoModificableError, match="El pedido ya fue confirmado y no admite cambios"):
        repos.registrar()


def test_id_de_pedido_invalido(repos) -> None:
    with pytest.raises(DatosPedidoInvalidosError, match="El identificador del pedido no es válido"):
        repos.registrar("abc")


def test_falla_de_base_de_datos(repos) -> None:
    class Caido(InMemoryPedidoRepository):
        def obtener(self, id_pedido):
            raise ConnectionError("BD no disponible")

    repos.pedidos = Caido()
    with pytest.raises(PersistenciaPedidoError, match="No fue posible registrar las preferencias del pedido"):
        repos.registrar()
