from datetime import date, datetime, time

import pytest

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.entities.viaje_programado import ViajeProgramado
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError
from app.domain.exceptions.progreso_trayecto import (
    FechaProgresoInvalidaError,
    PersistenciaProgresoError,
    ViajeNoProgramadoError,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import InMemoryRutaTransporteRepository
from app.repositories.adapters.in_memory_viaje_programado_repository import InMemoryViajeProgramadoRepository
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.consultar_progreso_trayecto import ConsultarProgresoTrayectoUseCase


FECHA = date(2027, 2, 5)


def en(dia: date, hora: str) -> datetime:
    return datetime.combine(dia, time.fromisoformat(hora), tzinfo=ZONA_HORARIA_COLOMBIA)


@pytest.fixture
def rutas() -> InMemoryRutaTransporteRepository:
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        ParadaRuta(3, "Salento", hora_programada="08:30"),
        ParadaRuta(2, "Reserva", hora_programada="07:45"),
        ParadaRuta(1, "Terminal", hora_programada="07:00"),
    )))
    repo.crear_si_no_existe(RutaTransporte(46, "Con parada sin hora", paradas=(
        ParadaRuta(1, "Salida", hora_programada="10:00"),
        ParadaRuta(2, "Mirador"),
    )))
    return repo


@pytest.fixture
def viajes() -> InMemoryViajeProgramadoRepository:
    repo = InMemoryViajeProgramadoRepository()
    repo.crear_si_no_existe(ViajeProgramado(44, FECHA, time(7, 0), time(9, 30)))
    repo.crear_si_no_existe(ViajeProgramado(46, FECHA, time(10, 0), time(12, 0)))
    return repo


def consultar(rutas, viajes, ahora, id_ruta=44, fecha="2027-02-05"):
    return ConsultarProgresoTrayectoUseCase(rutas, viajes, lambda: ahora).ejecutar(id_ruta, fecha).data


# ── Cálculo del porcentaje con la hora simulada ─────────────────────────


@pytest.mark.parametrize(
    ("ahora", "porcentaje", "completadas", "estado"),
    [
        (en(FECHA, "06:00"), 0.0, 0, "PROGRAMADO"),
        (en(FECHA, "07:00"), 0.0, 1, "EN_CURSO"),
        (en(FECHA, "07:44"), 29.3, 1, "EN_CURSO"),
        (en(FECHA, "08:15"), 50.0, 2, "EN_CURSO"),
        (en(FECHA, "09:00"), 80.0, 3, "EN_CURSO"),
        (en(FECHA, "09:30"), 100.0, 3, "FINALIZADO"),
        (en(FECHA, "18:00"), 100.0, 3, "FINALIZADO"),
        (en(date(2027, 2, 4), "08:15"), 0.0, 0, "PROGRAMADO"),
        (en(date(2027, 2, 6), "08:15"), 100.0, 3, "FINALIZADO"),
    ],
)
def test_avance_segun_la_hora(rutas, viajes, ahora, porcentaje, completadas, estado) -> None:
    data = consultar(rutas, viajes, ahora)
    assert (data.porcentaje_avance, data.paradas_completadas, data.estado_viaje) == (porcentaje, completadas, estado)
    assert data.total_paradas == 3


def test_caso1_datos_completos(rutas, viajes) -> None:
    data = consultar(rutas, viajes, en(FECHA, "08:15"))
    assert (data.id_ruta, data.fecha, data.hora_inicio, data.hora_fin, data.hora_consulta) == (
        44, "2027-02-05", "07:00", "09:30", "08:15",
    )


def test_parada_sin_hora_solo_cuenta_al_finalizar(rutas, viajes) -> None:
    assert consultar(rutas, viajes, en(FECHA, "11:00"), id_ruta=46).paradas_completadas == 1
    assert consultar(rutas, viajes, en(FECHA, "12:00"), id_ruta=46).paradas_completadas == 2


def test_viaje_sin_duracion() -> None:
    viaje = ViajeProgramado(1, FECHA, time(8, 0), time(8, 0))
    assert (viaje.porcentaje_en(en(FECHA, "07:59")), viaje.porcentaje_en(en(FECHA, "08:00"))) == (0.0, 100.0)


# ── 400, 404 y 503 ──────────────────────────────────────────────────────


@pytest.mark.parametrize("fecha", ["05-02-2027", "2027/02/05", "2027-02-30", "hoy"])
def test_fecha_con_formato_invalido(rutas, viajes, fecha) -> None:
    with pytest.raises(FechaProgresoInvalidaError, match="La fecha debe tener el formato YYYY-MM-DD"):
        consultar(rutas, viajes, en(FECHA, "08:15"), fecha=fecha)


@pytest.mark.parametrize("fecha", [None, "  "])
def test_fecha_obligatoria(rutas, viajes, fecha) -> None:
    with pytest.raises(FechaProgresoInvalidaError, match="Debe indicar la fecha del viaje"):
        consultar(rutas, viajes, en(FECHA, "08:15"), fecha=fecha)


@pytest.mark.parametrize("id_ruta", ["abc", "0", "-1"])
def test_id_de_ruta_invalido(rutas, viajes, id_ruta) -> None:
    with pytest.raises(IdentificadorRutaInvalidoError):
        consultar(rutas, viajes, en(FECHA, "08:15"), id_ruta=id_ruta)


@pytest.mark.parametrize(("id_ruta", "fecha"), [(44, "2027-03-01"), (9999, "2027-02-05")])
def test_sin_viaje_programado(rutas, viajes, id_ruta, fecha) -> None:
    with pytest.raises(ViajeNoProgramadoError, match="No existe un viaje programado para la ruta y la fecha indicadas"):
        consultar(rutas, viajes, en(FECHA, "08:15"), id_ruta=id_ruta, fecha=fecha)


def test_falla_de_base_de_datos(rutas) -> None:
    class Caido(InMemoryViajeProgramadoRepository):
        def obtener(self, id_ruta, fecha):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaProgresoError, match="No fue posible consultar el progreso del trayecto"):
        consultar(rutas, Caido(), en(FECHA, "08:15"))
