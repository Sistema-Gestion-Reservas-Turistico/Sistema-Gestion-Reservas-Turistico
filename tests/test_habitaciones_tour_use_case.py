import pytest

from app.domain.entities.huesped import (
    LIMPIEZA_EN_LIMPIEZA,
    LIMPIEZA_FUERA_DE_SERVICIO,
    OCUPACION_OCUPADA,
    Habitacion,
    Huesped,
)
from app.domain.entities.tour import Tour
from app.domain.exceptions.habitaciones_tour import (
    IdentificadorTourInvalidoError,
    PersistenciaHabitacionesTourError,
    TourDelGuiaNoEncontradoError,
)
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.repositories.adapters.in_memory_tour_repository import InMemoryTourRepository
from app.services.use_cases.consultar_habitaciones_tour import ConsultarHabitacionesTourUseCase


GUIA = 5
OTRO_GUIA = 77


class Entorno:
    """801: habitaciones 101 (ocupada) y 102 (libre, en limpieza). 802: sin habitaciones."""

    def __init__(self) -> None:
        self.huespedes = InMemoryHuespedRepository()
        for habitacion in (
            Habitacion(101, 27, "101", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA),
            Habitacion(102, 27, "102", "DOBLE", 2, limpieza=LIMPIEZA_EN_LIMPIEZA),
            Habitacion(204, 27, "204", "DOBLE", 2),
        ):
            self.huespedes.crear_habitacion_si_no_existe(habitacion)
        self.huespedes.crear_si_no_existe(
            Huesped(7001, "Ana Gómez", 301, GUIA, id_habitacion=101, personas=2, acompanantes=("Luis Díaz",))
        )
        self.tours = InMemoryTourRepository()
        self.tours.crear_si_no_existe(Tour(801, 301, GUIA, 27, habitaciones=(102, 101)))
        self.tours.crear_si_no_existe(Tour(802, 302, GUIA, 27))
        self.tours.crear_si_no_existe(Tour(803, 303, OTRO_GUIA, 27, habitaciones=(204,)))

    def consultar(self, id_tour=801, id_guia=GUIA):
        return ConsultarHabitacionesTourUseCase(self.tours, self.huespedes).ejecutar(id_tour, id_guia)


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


def resumen(respuesta) -> list[tuple]:
    return [
        (h.numero, h.tipo_habitacion, h.estado_ocupacion, h.estado_limpieza, h.huespedes)
        for h in respuesta.data.habitaciones
    ]


# ── Armado del estado por habitación ────────────────────────────────────


def test_estado_de_las_habitaciones_del_ejemplo(entorno) -> None:
    respuesta = entorno.consultar()

    assert (respuesta.success, respuesta.mensaje) == (True, "Consulta de habitaciones del tour exitosa")
    assert (respuesta.data.id_tour, respuesta.data.id_alojamiento, respuesta.data.total) == (801, 27, 2)
    assert resumen(respuesta) == [
        ("101", "DOBLE", "OCUPADA", "LIMPIA", ["Ana Gómez", "Luis Díaz"]),
        ("102", "DOBLE", "LIBRE", "EN_LIMPIEZA", []),
    ]


def test_cada_consulta_refleja_el_estado_actual(entorno) -> None:
    from datetime import datetime

    entorno.huespedes.actualizar_limpieza(102, LIMPIEZA_FUERA_DE_SERVICIO, datetime(2027, 2, 6, 11))
    assert resumen(entorno.consultar())[1][3] == "FUERA_DE_SERVICIO"


def test_traslado_deja_la_habitacion_libre_y_en_limpieza(entorno) -> None:
    entorno.huespedes.trasladar(7001, 204)
    assert resumen(entorno.consultar())[0] == ("101", "DOBLE", "LIBRE", "EN_LIMPIEZA", [])


def test_varios_huespedes_en_una_habitacion(entorno) -> None:
    entorno.huespedes.crear_si_no_existe(Huesped(7003, "Marta Ríos", 301, GUIA, id_habitacion=101))
    assert resumen(entorno.consultar())[0][4] == ["Ana Gómez", "Luis Díaz", "Marta Ríos"]


def test_orden_por_numero_y_omite_habitaciones_inexistentes(entorno) -> None:
    entorno.huespedes.crear_habitacion_si_no_existe(Habitacion(1001, 27, "1001", "SUITE", 4))
    entorno.tours = InMemoryTourRepository()
    entorno.tours.crear_si_no_existe(Tour(801, 301, GUIA, 27, habitaciones=(1001, 9999, 102, 101)))
    respuesta = entorno.consultar()
    assert ([h.numero for h in respuesta.data.habitaciones], respuesta.data.total) == (["101", "102", "1001"], 3)


def test_tour_sin_habitaciones_responde_lista_vacia_sin_exito(entorno) -> None:
    respuesta = entorno.consultar(802)
    assert (respuesta.success, respuesta.mensaje) == (False, "El tour no tiene habitaciones asignadas")
    assert (respuesta.data.id_tour, respuesta.data.total, respuesta.data.habitaciones) == (802, 0, [])


# ── Propiedad del tour ──────────────────────────────────────────────────


@pytest.mark.parametrize("id_tour", [9999, 803])
def test_tour_inexistente_o_de_otro_guia(entorno, id_tour) -> None:
    with pytest.raises(TourDelGuiaNoEncontradoError, match="No existe un tour asignado al guía con el identificador indicado"):
        entorno.consultar(id_tour)


@pytest.mark.parametrize("id_tour", ["abc", "0", "-1", "8.5", " ", True])
def test_identificador_invalido(entorno, id_tour) -> None:
    with pytest.raises(IdentificadorTourInvalidoError, match="El identificador del tour no es válido"):
        entorno.consultar(id_tour)


def test_identificador_en_texto_valido(entorno) -> None:
    assert entorno.consultar(" 801 ").data.id_tour == 801


# ── Falla de base de datos ──────────────────────────────────────────────


def test_falla_al_leer_el_tour(entorno) -> None:
    class Caido(InMemoryTourRepository):
        def obtener(self, id_tour):
            raise ConnectionError("BD no disponible")

    entorno.tours = Caido()
    with pytest.raises(PersistenciaHabitacionesTourError, match="No fue posible consultar las habitaciones del tour"):
        entorno.consultar()


def test_falla_al_leer_las_habitaciones(entorno) -> None:
    class Caido(InMemoryHuespedRepository):
        def habitaciones_con_huespedes(self, ids_habitacion):
            raise ConnectionError("BD no disponible")

    entorno.huespedes = Caido()
    with pytest.raises(PersistenciaHabitacionesTourError):
        entorno.consultar()
