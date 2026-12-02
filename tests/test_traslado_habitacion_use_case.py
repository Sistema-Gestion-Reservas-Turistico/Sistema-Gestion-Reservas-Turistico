from datetime import datetime, timedelta, timezone

import pytest

from app.domain.entities.huesped import (
    LIMPIEZA_EN_LIMPIEZA,
    OCUPACION_OCUPADA,
    Habitacion,
    Huesped,
    motivo_destino_no_disponible,
)
from app.domain.exceptions.cargo_huesped import HuespedDelGuiaNoEncontradoError
from app.domain.exceptions.traslado_habitacion import (
    DatosTrasladoInvalidosError,
    HabitacionDestinoNoEncontradaError,
    HabitacionNoDisponibleError,
    HuespedSinHabitacionError,
    PersistenciaTrasladoError,
)
from app.domain.models.traslado_habitacion import TrasladarHuespedCreate
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.use_cases.trasladar_huesped_habitacion import TrasladarHuespedHabitacionUseCase


GUIA = 5
AHORA = datetime(2027, 2, 6, 10, 15, tzinfo=timezone(timedelta(hours=-5)))


@pytest.fixture
def repo() -> InMemoryHuespedRepository:
    r = InMemoryHuespedRepository()
    for habitacion in (
        Habitacion(101, 27, "101", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
        Habitacion(204, 27, "204", "DOBLE", 2),
        Habitacion(205, 27, "205", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
        Habitacion(206, 27, "206", "DOBLE", 2, limpieza=LIMPIEZA_EN_LIMPIEZA),
        Habitacion(207, 27, "207", "SENCILLA", 1),
        Habitacion(2801, 28, "101", "DOBLE", 2),
    ):
        r.crear_habitacion_si_no_existe(habitacion)
    r.crear_si_no_existe(Huesped(7001, "Laura", 301, GUIA, id_habitacion=101, personas=2))
    r.crear_si_no_existe(Huesped(7003, "Otro", 302, id_guia=99, id_habitacion=205))
    r.crear_si_no_existe(Huesped(7004, "Sin habitación", 301, GUIA))
    return r


def trasladar(repo, id_huesped=7001, destino=204, motivo="Ruido en la habitación", id_guia=GUIA):
    caso = TrasladarHuespedHabitacionUseCase(repo, lambda: AHORA)
    return caso.ejecutar(id_huesped, id_guia, TrasladarHuespedCreate(destino, motivo))


# ── Traslado y liberación de la habitación anterior ─────────────────────


def test_traslado_exitoso(repo) -> None:
    data = trasladar(repo).data
    assert (data.id_huesped, data.habitacion_anterior, data.habitacion_nueva, data.tipo_habitacion) == (7001, "101", "204", "DOBLE")
    assert (data.motivo, data.fecha_traslado) == ("Ruido en la habitación", "2027-02-06T10:15:00-05:00")


def test_libera_la_anterior_y_ocupa_la_nueva(repo) -> None:
    trasladar(repo)
    anterior, nueva = repo.obtener_habitacion(101), repo.obtener_habitacion(204)
    assert (anterior.ocupacion, anterior.limpieza) == ("LIBRE", "EN_LIMPIEZA")
    assert (nueva.ocupacion, nueva.limpieza) == ("OCUPADA", "LIMPIA")
    assert repo.obtener(7001).id_habitacion == 204


def test_la_anterior_no_se_puede_usar_hasta_limpiarla(repo) -> None:
    trasladar(repo)
    with pytest.raises(HabitacionNoDisponibleError, match="está EN_LIMPIEZA"):
        trasladar(repo, destino=101)


def test_motivo_opcional(repo) -> None:
    assert trasladar(repo, motivo=None).data.motivo == "Sin motivo indicado"


# ── Condiciones de la habitación de destino (409) ───────────────────────


@pytest.mark.parametrize(
    ("destino", "detalle"),
    [
        (205, "está OCUPADA"),
        (206, "está EN_LIMPIEZA"),
        (207, r"su capacidad \(1\) no cubre a 2 huéspedes"),
        (2801, "pertenece a otro alojamiento"),
    ],
)
def test_destino_no_disponible(repo, destino, detalle) -> None:
    with pytest.raises(HabitacionNoDisponibleError, match=f"La habitación de destino no está disponible: {detalle}"):
        trasladar(repo, destino=destino)
    assert repo.obtener(7001).id_habitacion == 101
    assert repo.obtener_habitacion(101).ocupacion == "OCUPADA"


def test_capacidad_justa_si_se_permite(repo) -> None:
    repo.crear_si_no_existe(Huesped(7005, "Solo", 301, GUIA, id_habitacion=204, personas=1))
    assert trasladar(repo, id_huesped=7005, destino=207).data.tipo_habitacion == "SENCILLA"


def test_regla_de_disponibilidad() -> None:
    huesped = Huesped(1, "x", 1, 1, id_habitacion=1, personas=2)
    origen = Habitacion(1, 27, "1", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA)
    assert motivo_destino_no_disponible(huesped, origen, Habitacion(2, 27, "2", "TRIPLE", 3)) is None


def test_huesped_sin_habitacion(repo) -> None:
    with pytest.raises(HuespedSinHabitacionError):
        trasladar(repo, id_huesped=7004)


# ── 400 y 404 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("destino", "mensaje"),
    [
        (None, "Debe indicar la habitación de destino"),
        (0, "debe ser un entero positivo"),
        ("204", "debe ser un entero positivo"),
        (101, "La habitación de destino es la misma que ocupa el huésped"),
    ],
)
def test_destino_invalido(repo, destino, mensaje) -> None:
    with pytest.raises(DatosTrasladoInvalidosError, match=mensaje):
        trasladar(repo, destino=destino)


def test_motivo_demasiado_largo(repo) -> None:
    with pytest.raises(DatosTrasladoInvalidosError, match="no puede superar 200 caracteres"):
        trasladar(repo, motivo="x" * 201)


@pytest.mark.parametrize("id_huesped", [9999, 7003])
def test_huesped_inexistente_o_de_otro_guia(repo, id_huesped) -> None:
    with pytest.raises(HuespedDelGuiaNoEncontradoError):
        trasladar(repo, id_huesped=id_huesped)


def test_habitacion_inexistente(repo) -> None:
    with pytest.raises(HabitacionDestinoNoEncontradaError, match="No existe la habitación de destino indicada"):
        trasladar(repo, destino=999)


def test_falla_de_base_de_datos(repo) -> None:
    class Caido(InMemoryHuespedRepository):
        def obtener(self, id_huesped):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaTrasladoError, match="No fue posible trasladar al huésped"):
        trasladar(Caido())
