import pytest

from app.domain.entities.reserva import Reserva
from app.domain.exceptions.reserva import (
    DatosMetodoPagoInvalidosError,
    MetodoPagoNoDisponibleError,
    PersistenciaMetodoPagoError,
    ReservaNoEditableError,
    ReservaNoEncontradaError,
)
from app.domain.models.metodo_pago_reserva import SeleccionarMetodoPagoCreate
from app.domain.models.parametros_pagos import METODO_PAGO
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_reserva_repository import (
    InMemoryReservaRepository,
)
from app.repositories.adapters.in_memory_usuario_repository import (
    InMemoryUsuarioRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_pagos import CargarParametrosPagos
from app.services.use_cases.cargar_parametros_usuarios import CargarParametrosUsuarios
from app.services.use_cases.cargar_reservas_demostracion import (
    CargarReservasDemostracion,
)
from app.services.use_cases.seleccionar_metodo_pago import SeleccionarMetodoPagoUseCase


CLIENTE = 5
OTRO_CLIENTE = 6
PSE = SeleccionarMetodoPagoCreate(metodo_pago="PSE")


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """METODO_PAGO de HU-03: TARJETA_CREDITO y PSE activos."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPagos(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def reservas() -> InMemoryReservaRepository:
    repo = InMemoryReservaRepository()
    repo.crear_si_no_existe(Reserva(9001, CLIENTE, 301))
    repo.crear_si_no_existe(Reserva(9002, CLIENTE, 302, estado_reserva="PAGADA", metodo_pago="TARJETA_CREDITO"))
    repo.crear_si_no_existe(Reserva(9003, CLIENTE, 301, estado_reserva="CANCELADA"))
    repo.crear_si_no_existe(Reserva(9004, OTRO_CLIENTE, 301))
    return repo


@pytest.fixture
def caso(reservas, valores) -> SeleccionarMetodoPagoUseCase:
    return SeleccionarMetodoPagoUseCase(reservas, valores)


def desactivar(valores, codigo: str) -> None:
    valor = next(v for v in valores.listar(METODO_PAGO) if v.codigo == codigo)
    valores.actualizar_estado(METODO_PAGO, valor.id, False)


# ── Selección y cambio de método ────────────────────────────────────────


def test_selecciona_pse(caso, reservas) -> None:
    respuesta = caso.ejecutar(9001, CLIENTE, PSE)

    assert respuesta.success is True
    assert respuesta.mensaje == "Método de pago seleccionado exitosamente"
    data = respuesta.data
    assert (data.id_reserva, data.metodo_pago, data.nombre, data.estado_reserva) == (
        9001, "PSE", "PSE", "PENDIENTE_PAGO",
    )
    # Queda guardado para HU-58.
    assert reservas.obtener_por_id(9001).metodo_pago == "PSE"


def test_normaliza_al_codigo_registrado(caso) -> None:
    data = caso.ejecutar("9001", CLIENTE, SeleccionarMetodoPagoCreate(" tarjeta_credito ")).data
    assert (data.metodo_pago, data.nombre) == ("TARJETA_CREDITO", "Tarjeta de crédito")


def test_puede_cambiar_el_metodo_mientras_este_pendiente(caso, reservas) -> None:
    caso.ejecutar(9001, CLIENTE, PSE)
    caso.ejecutar(9001, CLIENTE, SeleccionarMetodoPagoCreate("TARJETA_CREDITO"))
    assert reservas.obtener_por_id(9001).metodo_pago == "TARJETA_CREDITO"


def test_elegir_el_mismo_metodo_otra_vez(caso) -> None:
    caso.ejecutar(9001, CLIENTE, PSE)
    assert caso.ejecutar(9001, CLIENTE, PSE).data.metodo_pago == "PSE"


# ── Estado de la reserva ────────────────────────────────────────────────


@pytest.mark.parametrize("id_reserva", [9002, 9003])
def test_reserva_pagada_o_cancelada(caso, reservas, id_reserva) -> None:
    antes = reservas.obtener_por_id(id_reserva).metodo_pago
    with pytest.raises(ReservaNoEditableError, match="^La reserva ya no admite cambios en el método de pago$"):
        caso.ejecutar(id_reserva, CLIENTE, PSE)
    assert reservas.obtener_por_id(id_reserva).metodo_pago == antes


def test_se_pago_entre_la_consulta_y_el_guardado(reservas, valores) -> None:
    """El repositorio revisa el estado al guardar (como un UPDATE ... WHERE)."""
    original = reservas.obtener_por_id

    def leer_y_pagar(id_reserva):
        reserva = original(id_reserva)
        reservas._reservas[id_reserva] = Reserva(9001, CLIENTE, 301, estado_reserva="PAGADA")
        return reserva

    reservas.obtener_por_id = leer_y_pagar
    with pytest.raises(ReservaNoEditableError):
        SeleccionarMetodoPagoUseCase(reservas, valores).ejecutar(9001, CLIENTE, PSE)


@pytest.mark.parametrize("id_reserva", [9999, 9004])
def test_reserva_inexistente_o_de_otro_cliente(caso, reservas, id_reserva) -> None:
    with pytest.raises(ReservaNoEncontradaError, match="^No existe una reserva con el identificador indicado$"):
        caso.ejecutar(id_reserva, CLIENTE, PSE)


# ── Validación contra parámetros (HU-03) ────────────────────────────────


@pytest.mark.parametrize("metodo", ["CHEQUE", "EFECTIVO", "PS E"])
def test_metodo_inexistente(caso, metodo) -> None:
    with pytest.raises(MetodoPagoNoDisponibleError, match="^El método de pago seleccionado no está disponible$"):
        caso.ejecutar(9001, CLIENTE, SeleccionarMetodoPagoCreate(metodo))


def test_metodo_inactivo(caso, valores, reservas) -> None:
    desactivar(valores, "PSE")
    with pytest.raises(MetodoPagoNoDisponibleError):
        caso.ejecutar(9001, CLIENTE, PSE)
    assert reservas.obtener_por_id(9001).metodo_pago is None


@pytest.mark.parametrize("metodo", [None, "", "   "])
def test_metodo_faltante(caso, metodo) -> None:
    with pytest.raises(DatosMetodoPagoInvalidosError, match="^Debe indicar el método de pago$"):
        caso.ejecutar(9001, CLIENTE, SeleccionarMetodoPagoCreate(metodo))


@pytest.mark.parametrize("id_reserva", ["abc", "0", "-1", 0, True])
def test_identificador_invalido(caso, id_reserva) -> None:
    with pytest.raises(DatosMetodoPagoInvalidosError, match="^El identificador de la reserva no es válido$"):
        caso.ejecutar(id_reserva, CLIENTE, PSE)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("reservas", "obtener_por_id"), ("reservas", "actualizar_metodo_pago"), ("valores", "listar_activos")],
)
def test_falla_de_base_de_datos(reservas, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"reservas": reservas, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaMetodoPagoError, match="^No fue posible registrar el método de pago$"):
        SeleccionarMetodoPagoUseCase(reservas, valores).ejecutar(9001, CLIENTE, PSE)


# ── Datos de demostración ───────────────────────────────────────────────


def test_reservas_de_demostracion() -> None:
    categorias, valores = InMemoryCategoriaParametroRepository(), InMemoryValoresCategoriaRepository()
    usuarios, reservas = InMemoryUsuarioRepository(), InMemoryReservaRepository()
    CargarParametrosUsuarios(categorias, valores, usuarios).ejecutar()
    CargarReservasDemostracion(reservas, usuarios).ejecutar()
    CargarReservasDemostracion(reservas, usuarios).ejecutar()  # idempotente

    cliente = usuarios.buscar_por_correo("cliente.activo@correo.com")
    estados = {i: reservas.obtener_por_id(i).estado_reserva for i in (9001, 9002, 9003)}
    assert estados == {9001: "PENDIENTE_PAGO", 9002: "PAGADA", 9003: "CANCELADA"}
    assert all(reservas.obtener_por_id(i).id_cliente == cliente.id for i in estados)


def test_sin_cliente_de_prueba_no_siembra_nada() -> None:
    reservas = InMemoryReservaRepository()
    CargarReservasDemostracion(reservas, InMemoryUsuarioRepository()).ejecutar()
    assert reservas.obtener_por_id(9001) is None
