import pytest

from app.domain.entities.huesped import ESTADO_CUENTA_CERRADA, CargoHuesped, Huesped
from app.domain.exceptions.cargo_huesped import (
    DatosCargoInvalidosError,
    EstadoCuentaCerradoError,
    HuespedDelGuiaNoEncontradoError,
    PersistenciaCargoError,
)
from app.domain.models.cargo_huesped import RegistrarCargoCreate
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.use_cases.registrar_cargo_huesped import (
    RegistrarCargoHuespedUseCase,
    validar_monto,
)


GUIA = 5


@pytest.fixture
def repositorio() -> InMemoryHuespedRepository:
    repo = InMemoryHuespedRepository()
    repo.crear_si_no_existe(
        Huesped(7001, "Laura", 301, GUIA),
        [CargoHuesped(4999, 7001, "Lavandería", 20000), CargoHuesped(5000, 7001, "Restaurante", 30000)],
    )
    repo.crear_si_no_existe(Huesped(7002, "Carlos", 301, GUIA, ESTADO_CUENTA_CERRADA))
    repo.crear_si_no_existe(Huesped(7003, "Otro", 302, id_guia=99))
    return repo


def registrar(repo, id_huesped=7001, id_guia=GUIA, concepto="Minibar", monto=35000):
    return RegistrarCargoHuespedUseCase(repo).ejecutar(id_huesped, id_guia, RegistrarCargoCreate(concepto, monto))


# ── Suma acumulada ──────────────────────────────────────────────────────


def test_registra_y_suma_los_cargos_previos(repositorio) -> None:
    data = registrar(repositorio).data
    assert (data.id_cargo, data.monto, data.total_cargos, data.moneda) == (5001, 35000, 85000, "COP")


def test_el_total_acumula_cargos_sucesivos(repositorio) -> None:
    registrar(repositorio)
    data = registrar(repositorio, concepto="Room service", monto=15000).data
    assert (data.id_cargo, data.total_cargos) == (5002, 100000)
    assert sum(c.monto for c in repositorio.listar_cargos(7001)) == 100000


def test_primer_cargo_de_un_huesped_sin_cargos() -> None:
    repo = InMemoryHuespedRepository()
    repo.crear_si_no_existe(Huesped(10, "Nuevo", 301, GUIA))
    data = registrar(repo, id_huesped=10, monto=12000).data
    assert (data.id_cargo, data.total_cargos) == (1, 12000)


def test_el_total_es_solo_del_huesped(repositorio) -> None:
    repositorio.crear_si_no_existe(Huesped(7004, "Ana", 301, GUIA), [CargoHuesped(6000, 7004, "Spa", 99000)])
    assert registrar(repositorio).data.total_cargos == 85000


def test_normaliza_el_concepto(repositorio) -> None:
    assert registrar(repositorio, concepto="  Mini   bar ").data.concepto == "Mini bar"


# ── Validación del monto y del concepto ─────────────────────────────────


@pytest.mark.parametrize("monto", [0, -1, -35000, 0.0, None, "35000", True, [], {}])
def test_monto_invalido(monto) -> None:
    with pytest.raises(DatosCargoInvalidosError, match="El monto debe ser un número mayor a 0"):
        validar_monto(monto)


@pytest.mark.parametrize(("monto", "esperado"), [(1, 1), (35000, 35000), (35000.0, 35000)])
def test_monto_valido(monto, esperado) -> None:
    assert validar_monto(monto) == esperado


def test_monto_con_decimales() -> None:
    with pytest.raises(DatosCargoInvalidosError, match="entero en pesos"):
        validar_monto(35000.5)


@pytest.mark.parametrize(
    ("concepto", "mensaje"),
    [
        (None, "Debe indicar el concepto del cargo"),
        ("   ", "Debe indicar el concepto del cargo"),
        (123, "El concepto del cargo debe ser texto"),
        ("x" * 101, "no puede superar 100 caracteres"),
    ],
)
def test_concepto_invalido(repositorio, concepto, mensaje) -> None:
    with pytest.raises(DatosCargoInvalidosError, match=mensaje):
        registrar(repositorio, concepto=concepto)


@pytest.mark.parametrize("id_huesped", ["abc", "0", "-3", 0, "1.5"])
def test_id_invalido(repositorio, id_huesped) -> None:
    with pytest.raises(DatosCargoInvalidosError, match="El identificador del huésped no es válido"):
        registrar(repositorio, id_huesped=id_huesped)


def test_valida_formato_antes_de_buscar_al_huesped(repositorio) -> None:
    with pytest.raises(DatosCargoInvalidosError):
        registrar(repositorio, id_huesped=9999, monto=0)


# ── Huésped, estado de cuenta y persistencia ────────────────────────────


@pytest.mark.parametrize("id_huesped", [9999, 7003])
def test_huesped_inexistente_o_de_otro_guia(repositorio, id_huesped) -> None:
    with pytest.raises(HuespedDelGuiaNoEncontradoError):
        registrar(repositorio, id_huesped=id_huesped)


def test_estado_de_cuenta_cerrado_no_guarda_el_cargo(repositorio) -> None:
    with pytest.raises(EstadoCuentaCerradoError, match="El estado de cuenta del huésped está cerrado"):
        registrar(repositorio, id_huesped=7002)
    assert repositorio.listar_cargos(7002) == []


def test_falla_del_repositorio(repositorio) -> None:
    class Caido(InMemoryHuespedRepository):
        def obtener(self, id_huesped):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaCargoError, match="No fue posible registrar el cargo del huésped"):
        registrar(Caido())


def test_seed_es_idempotente(repositorio) -> None:
    repositorio.crear_si_no_existe(Huesped(7001, "Cambio", 999, 1), [CargoHuesped(4999, 7001, "X", 1)])
    assert repositorio.obtener(7001).nombre == "Laura"
    assert sum(c.monto for c in repositorio.listar_cargos(7001)) == 50000
