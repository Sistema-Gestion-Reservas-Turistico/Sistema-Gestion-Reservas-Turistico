from datetime import date, datetime

import pytest

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.exceptions.disponibilidad_item import (
    DatosDisponibilidadInvalidosError,
    ItemCartaNoEncontradoError,
    PersistenciaDisponibilidadError,
)
from app.domain.exceptions.pedido import ItemNoDisponibleError
from app.domain.models.pedido import RegistrarPedidoCreate
from app.repositories.adapters.in_memory_menu_especial_repository import InMemoryMenuEspecialRepository
from app.repositories.adapters.in_memory_pedido_repository import InMemoryPedidoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.use_cases.actualizar_disponibilidad_item import ActualizarDisponibilidadItemUseCase
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase
from app.services.use_cases.registrar_pedido import ConfirmarPedidoUseCase, RegistrarPedidoUseCase


CLIENTE = 1
AHORA = datetime(2026, 10, 25, 14, 30, tzinfo=ZONA_HORARIA_COLOMBIA)
DESPUES = datetime(2026, 10, 26, 9, 0, tzinfo=ZONA_HORARIA_COLOMBIA)


class Entorno:
    """12: 1024 DISPONIBLE, 1032 PAUSADO, 1033 AGOTADO. 13 (inactivo): 1301."""

    def __init__(self) -> None:
        self.restaurantes = InMemoryRestauranteRepository()
        self.restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
            ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000),
            ItemMenu("Bowl de vegetales", "ALMUERZO", estado="PAUSADO", id_item=1032, precio=21000),
            ItemMenu("Desayuno continental", "DESAYUNO", estado="AGOTADO", id_item=1033, precio=19000),
        )))
        self.restaurantes.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO", menu=(
            ItemMenu("Arepa", "DESAYUNO", id_item=1301),
        )))
        self.pedidos = InMemoryPedidoRepository()
        self.ahora = AHORA

    def actualizar(self, id_item=1024, disponible=False, motivo="Insumo agotado"):
        caso = ActualizarDisponibilidadItemUseCase(self.restaurantes, lambda: self.ahora)
        return caso.ejecutar(id_item, disponible, motivo)

    def item(self, id_item: int) -> ItemMenu:
        return next(i for r in (12, 13) for i in self.restaurantes.obtener_por_id(r).menu if i.id_item == id_item)

    def pedir(self, id_item=1024):
        caso = RegistrarPedidoUseCase(
            self.restaurantes, InMemoryMenuEspecialRepository(), InMemoryReservaRepository(), self.pedidos,
            lambda: date(2026, 10, 25),
        )
        return caso.ejecutar(CLIENTE, RegistrarPedidoCreate(12, [{"id_item": id_item, "cantidad": 1}]))


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


# ── Cambio entre DISPONIBLE y PAUSADO ───────────────────────────────────


def test_pausa_un_platillo_disponible(entorno) -> None:
    respuesta = entorno.actualizar()
    data = respuesta.data

    assert respuesta.mensaje == "Disponibilidad del ítem actualizada exitosamente"
    assert (data.id_item, data.nombre, data.disponible, data.estado, data.motivo, data.fecha_actualizacion) == (
        1024, "Bandeja paisa", False, "PAUSADO", "Insumo agotado", "2026-10-25T14:30:00-05:00",
    )
    guardado = entorno.item(1024)
    assert (guardado.estado, guardado.motivo_disponibilidad, guardado.fecha_actualizacion) == (
        "PAUSADO", "Insumo agotado", AHORA,
    )


def test_reactiva_un_platillo_pausado_sin_motivo(entorno) -> None:
    data = entorno.actualizar(1032, True, None).data
    assert (data.disponible, data.estado, data.motivo) == (True, "DISPONIBLE", None)


def test_pausar_y_reactivar_reemplaza_el_motivo(entorno) -> None:
    entorno.actualizar()
    entorno.ahora = DESPUES
    data = entorno.actualizar(disponible=True, motivo="  Insumo   restablecido ").data
    assert (data.estado, data.motivo, data.fecha_actualizacion) == (
        "DISPONIBLE", "Insumo restablecido", "2026-10-26T09:00:00-05:00",
    )


@pytest.mark.parametrize(("disponible", "estado"), [(True, "DISPONIBLE"), (False, "PAUSADO")])
def test_un_item_agotado_se_puede_pausar_o_reactivar(entorno, disponible, estado) -> None:
    respuesta = entorno.actualizar(1033, disponible)
    assert (respuesta.mensaje, respuesta.data.estado) == ("Disponibilidad del ítem actualizada exitosamente", estado)


def test_item_de_restaurante_inactivo_tambien_existe(entorno) -> None:
    assert entorno.actualizar(1301).data.estado == "PAUSADO"


# ── Mismo estado: 200 sin cambios ───────────────────────────────────────


def test_mismo_estado_no_cambia_nada(entorno) -> None:
    entorno.actualizar()
    entorno.ahora = DESPUES
    respuesta = entorno.actualizar(motivo="Otro motivo")

    assert respuesta.mensaje == "El ítem ya tenía la disponibilidad solicitada; no se realizaron cambios"
    assert (respuesta.data.motivo, respuesta.data.fecha_actualizacion) == ("Insumo agotado", "2026-10-25T14:30:00-05:00")
    assert entorno.item(1024).fecha_actualizacion == AHORA


def test_mismo_estado_sin_cambios_previos_informa_la_hora_actual(entorno) -> None:
    respuesta = entorno.actualizar(disponible=True, motivo=None)
    assert respuesta.mensaje.startswith("El ítem ya tenía la disponibilidad solicitada")
    assert (respuesta.data.estado, respuesta.data.fecha_actualizacion) == ("DISPONIBLE", "2026-10-25T14:30:00-05:00")
    assert entorno.item(1024).fecha_actualizacion is None


# ── Efecto en la carta y en los pedidos ─────────────────────────────────


def test_item_pausado_no_aparece_en_la_carta(entorno) -> None:
    class Valores:
        def listar(self, categoria):
            return []

    entorno.actualizar()
    carta = ConsultarMenuRestauranteUseCase(entorno.restaurantes, Valores()).ejecutar(12)
    assert 1024 not in [i.id_item for i in carta.data.items]


def test_item_pausado_no_entra_a_un_pedido_nuevo(entorno) -> None:
    entorno.actualizar()
    with pytest.raises(ItemNoDisponibleError):
        entorno.pedir()


def test_pedido_confirmado_no_cambia_al_pausar(entorno) -> None:
    entorno.pedir()
    ConfirmarPedidoUseCase(entorno.pedidos, entorno.restaurantes).ejecutar(1, CLIENTE)
    antes = entorno.pedidos.obtener(1)

    entorno.actualizar()

    despues = entorno.pedidos.obtener(1)
    assert despues == antes
    assert (despues.estado, [i.id_item for i in despues.items]) == ("CONFIRMADO", [1024])


def test_borrador_con_item_pausado_no_se_puede_confirmar(entorno) -> None:
    entorno.pedir()
    entorno.actualizar()
    with pytest.raises(ItemNoDisponibleError):
        ConfirmarPedidoUseCase(entorno.pedidos, entorno.restaurantes).ejecutar(1, CLIENTE)


# ── Errores ─────────────────────────────────────────────────────────────


def test_item_inexistente(entorno) -> None:
    with pytest.raises(ItemCartaNoEncontradoError, match="No existe un ítem de carta con el identificador indicado"):
        entorno.actualizar(9999)


@pytest.mark.parametrize("disponible", [None, "no", "false", 0, 1])
def test_disponible_omitido_o_no_booleano(entorno, disponible) -> None:
    with pytest.raises(
        DatosDisponibilidadInvalidosError, match="El campo disponible es obligatorio y debe ser verdadero o falso"
    ):
        entorno.actualizar(disponible=disponible)


@pytest.mark.parametrize("id_item", ["abc", "0", "-1", "10.5", True])
def test_identificador_invalido(entorno, id_item) -> None:
    with pytest.raises(DatosDisponibilidadInvalidosError, match="El identificador del ítem no es válido"):
        entorno.actualizar(id_item)


@pytest.mark.parametrize(
    ("motivo", "mensaje"), [(123, "El motivo debe ser texto"), ("x" * 201, "El motivo no puede superar 200 caracteres")]
)
def test_motivo_invalido(entorno, motivo, mensaje) -> None:
    with pytest.raises(DatosDisponibilidadInvalidosError, match=mensaje):
        entorno.actualizar(motivo=motivo)


def test_motivo_en_blanco_queda_nulo(entorno) -> None:
    assert entorno.actualizar(motivo="   ").data.motivo is None


def test_falla_de_base_de_datos(entorno) -> None:
    class Caido(InMemoryRestauranteRepository):
        def actualizar_disponibilidad(self, id_item, estado, motivo, ahora):
            raise ConnectionError("BD no disponible")

    entorno.restaurantes = Caido()
    with pytest.raises(PersistenciaDisponibilidadError, match="No fue posible actualizar la disponibilidad del ítem"):
        entorno.actualizar()
