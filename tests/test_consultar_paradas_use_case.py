import pytest

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError, RutaNoEncontradaError
from app.domain.exceptions.paradas_ruta import PersistenciaParadasError
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.repositories.adapters.in_memory_usuario_repository import InMemoryUsuarioRepository
from app.repositories.adapters.in_memory_ruta_transporte_repository import InMemoryVehiculoRepository
from app.services.use_cases.cargar_rutas_transporte import CORREO_GUIA_DEMO, CargarRutasTransporte
from app.services.use_cases.consultar_paradas_ruta import ConsultarParadasRutaUseCase


@pytest.fixture
def rutas() -> InMemoryRutaTransporteRepository:
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        # Guardadas fuera de orden a propósito.
        ParadaRuta(3, "Reserva Natural Demo", tipo_parada="ATRACTIVO", hora_programada="09:00"),
        ParadaRuta(1, "Terminal de Armenia", tipo_parada="ORIGEN", hora_programada="07:00"),
        ParadaRuta(2, "Mirador de Salento", tipo_parada="INTERMEDIA", hora_programada="08:00"),
    )))
    repo.crear_si_no_existe(RutaTransporte(45, "Con paradas sin hora", paradas=(
        ParadaRuta(3, "Sin hora 3", tipo_parada="DESTINO"),
        ParadaRuta(2, "Sin hora 2", tipo_parada="INTERMEDIA"),
        ParadaRuta(1, "Salida", tipo_parada="ORIGEN", hora_programada="10:15"),
    )))
    repo.crear_si_no_existe(RutaTransporte(46, "Hora y orden distintos", paradas=(
        ParadaRuta(1, "Primera en el recorrido", tipo_parada="ORIGEN", hora_programada="11:00"),
        ParadaRuta(2, "Segunda en el recorrido", tipo_parada="DESTINO", hora_programada="06:30"),
    )))
    repo.crear_si_no_existe(RutaTransporte(50, "Sin paradas"))
    return repo


@pytest.fixture
def caso(rutas) -> ConsultarParadasRutaUseCase:
    return ConsultarParadasRutaUseCase(rutas)


def resumen(respuesta) -> list[tuple]:
    return [(p.orden, p.nombre, p.tipo_parada, p.hora_programada) for p in respuesta.data.paradas]


# ── Orden por hora programada ───────────────────────────────────────────


def test_paradas_en_orden_cronologico(caso) -> None:
    respuesta = caso.ejecutar("44")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de paradas exitosa"
    assert (respuesta.data.id_ruta, respuesta.data.total) == (44, 3)
    assert resumen(respuesta) == [
        (1, "Terminal de Armenia", "ORIGEN", "07:00"),
        (2, "Mirador de Salento", "INTERMEDIA", "08:00"),
        (3, "Reserva Natural Demo", "ATRACTIVO", "09:00"),
    ]


def test_ordena_por_hora_aunque_no_coincida_con_el_orden(caso) -> None:
    assert [p.hora_programada for p in caso.ejecutar(46).data.paradas] == ["06:30", "11:00"]


def test_las_paradas_sin_hora_van_al_final_en_orden_de_recorrido(caso) -> None:
    assert resumen(caso.ejecutar(45)) == [
        (1, "Salida", "ORIGEN", "10:15"),
        (2, "Sin hora 2", "INTERMEDIA", None),
        (3, "Sin hora 3", "DESTINO", None),
    ]


# ── Ruta sin paradas ────────────────────────────────────────────────────


def test_ruta_sin_paradas(caso) -> None:
    respuesta = caso.ejecutar(50)

    assert respuesta.success is False
    assert respuesta.mensaje == "La ruta no tiene paradas programadas"
    assert (respuesta.data.id_ruta, respuesta.data.total, respuesta.data.paradas) == (50, 0, [])


# ── 400 / 404 / 503 ─────────────────────────────────────────────────────


@pytest.mark.parametrize("id_ruta", ["abc", "0", "-1"])
def test_identificador_invalido(caso, id_ruta) -> None:
    with pytest.raises(IdentificadorRutaInvalidoError, match="^El identificador de la ruta no es válido$"):
        caso.ejecutar(id_ruta)


def test_ruta_inexistente(caso) -> None:
    with pytest.raises(RutaNoEncontradaError):
        caso.ejecutar(9999)


def test_falla_de_base_de_datos(rutas) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    rutas.obtener_por_id = caer

    with pytest.raises(PersistenciaParadasError, match="^No fue posible consultar las paradas de la ruta$"):
        ConsultarParadasRutaUseCase(rutas).ejecutar(44)


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion() -> None:
    usuarios, rutas = InMemoryUsuarioRepository(), InMemoryRutaTransporteRepository()
    CargarRutasTransporte(usuarios, InMemoryVehiculoRepository(), rutas).ejecutar()
    caso = ConsultarParadasRutaUseCase(rutas)

    assert [p.hora_programada for p in caso.ejecutar(44).data.paradas] == ["07:00", "07:45", "08:30"]
    assert caso.ejecutar(50).success is False
    assert usuarios.buscar_por_correo(CORREO_GUIA_DEMO).rol == "Guía"
