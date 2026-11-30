import pytest

from app.domain.entities.destino import Destino
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.exceptions.destinos_cercanos import (
    ParametroCercaniaInvalidoError,
    PersistenciaDestinosCercanosError,
)
from app.domain.value_objects.distancia import distancia_haversine_km
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.use_cases.cargar_destinos_geograficos import (
    CargarDestinosGeograficosUseCase,
)
from app.services.use_cases.consultar_destinos_cercanos import (
    ConsultarDestinosCercanosUseCase,
)


ARMENIA = (4.5339, -75.6811)


# ── Cálculo de distancia con pares conocidos ────────────────────────────


@pytest.mark.parametrize(
    ("origen", "destino", "esperado_km"),
    [
        (ARMENIA, ARMENIA, 0.0),
        (ARMENIA, (4.6372, -75.5712), 16.7),          # ejemplo de la historia
        ((4.7110, -74.0721), (6.2442, -75.5812), 238.7),  # Bogotá – Medellín (línea recta)
        ((0.0, 0.0), (0.0, 1.0), 111.2),              # 1° sobre el ecuador
        ((0.0, 0.0), (0.0, 180.0), 20015.1),          # media vuelta a la Tierra
    ],
)
def test_distancia_haversine_con_pares_conocidos(origen, destino, esperado_km) -> None:
    assert distancia_haversine_km(*origen, *destino) == pytest.approx(esperado_km, abs=0.5)


def test_la_distancia_es_simetrica() -> None:
    ida = distancia_haversine_km(*ARMENIA, 6.2442, -75.5812)
    vuelta = distancia_haversine_km(6.2442, -75.5812, *ARMENIA)
    assert ida == pytest.approx(vuelta)


# ── Caso de uso ─────────────────────────────────────────────────────────


@pytest.fixture
def territorios() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63)
    )
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63)
    )
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    for destino in (
        Destino(22, "Cocora", 63690, latitud=4.6380, longitud=-75.4870),       # ~24.4 km
        Destino(15, "Reserva", 63690, latitud=4.6372, longitud=-75.5712),      # ~16.7 km
        Destino(30, "Parque central", 63001, latitud=4.5340, longitud=-75.6810),  # ~0 km
        Destino(31, "Lejano", 63690, latitud=6.2442, longitud=-75.5812),       # ~190 km
        Destino(16, "Inactivo", 63001, latitud=4.5339, longitud=-75.6811, activo=False),
        Destino(17, "Sin coordenadas", 63001),
    ):
        repo.crear_si_no_existe(destino)
    return repo


@pytest.fixture
def caso(destinos, territorios) -> ConsultarDestinosCercanosUseCase:
    return ConsultarDestinosCercanosUseCase(destinos, territorios)


def test_filtra_por_radio_y_ordena_por_distancia(caso) -> None:
    respuesta = caso.ejecutar("4.5339", "-75.6811", "50")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de destinos cercanos exitosa"
    data = respuesta.data
    assert (data.referencia.latitud, data.referencia.longitud) == ARMENIA
    assert (data.radio_km, data.total) == (50.0, 3)
    assert [(d.id_destino, d.municipio, d.distancia_km) for d in data.destinos] == [
        (30, "Armenia", 0.0),
        (15, "Salento", 16.7),
        (22, "Salento", 24.4),
    ]


def test_ignora_inactivos_y_sin_coordenadas(caso) -> None:
    ids = [d.id_destino for d in caso.ejecutar(*ARMENIA, 1000).data.destinos]
    assert 16 not in ids and 17 not in ids
    assert ids == [30, 15, 22, 31]


def test_valores_por_defecto(caso) -> None:
    data = caso.ejecutar(*ARMENIA).data
    assert data.radio_km == 50.0
    assert [d.id_destino for d in data.destinos] == [30, 15, 22]


def test_limite_de_resultados(caso) -> None:
    data = caso.ejecutar(*ARMENIA, 1000, "2").data
    assert ([d.id_destino for d in data.destinos], data.total) == ([30, 15], 2)


def test_limite_por_defecto_es_10(destinos, territorios) -> None:
    for i in range(40, 55):
        destinos.crear_si_no_existe(Destino(i, f"D{i}", 63001, latitud=4.53, longitud=-75.68))
    data = ConsultarDestinosCercanosUseCase(destinos, territorios).ejecutar(*ARMENIA).data
    assert data.total == 10


def test_el_borde_del_radio_se_incluye(caso) -> None:
    distancia = distancia_haversine_km(*ARMENIA, 4.6372, -75.5712)
    ids = [d.id_destino for d in caso.ejecutar(*ARMENIA, distancia).data.destinos]
    assert ids == [30, 15]


def test_sin_destinos_en_el_radio(caso) -> None:
    respuesta = caso.ejecutar("4.6", "-75.0", "1")

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen destinos dentro del radio indicado"
    assert (respuesta.data.total, respuesta.data.destinos, respuesta.data.radio_km) == (0, [], 1.0)


@pytest.mark.parametrize(
    ("parametros", "mensaje"),
    [
        (("4.5339", None), "Debe indicar la latitud y la longitud de referencia"),
        ((None, "-75.6"), "Debe indicar la latitud y la longitud de referencia"),
        ((None, None), "Debe indicar la latitud y la longitud de referencia"),
        (("", " "), "Debe indicar la latitud y la longitud de referencia"),
        (("91", "0"), "La latitud debe estar entre -90 y 90"),
        (("-90.5", "0"), "La latitud debe estar entre -90 y 90"),
        (("abc", "0"), "La latitud debe estar entre -90 y 90"),
        (("nan", "0"), "La latitud debe estar entre -90 y 90"),
        (("0", "180.1"), "La longitud debe estar entre -180 y 180"),
        (("0", "inf"), "La longitud debe estar entre -180 y 180"),
        (("0", "0", "0"), "El radio_km debe ser un número mayor a 0"),
        (("0", "0", "-5"), "El radio_km debe ser un número mayor a 0"),
        (("0", "0", "diez"), "El radio_km debe ser un número mayor a 0"),
        (("0", "0", "10", "0"), "El limite debe ser un número entero mayor a 0"),
        (("0", "0", "10", "2.5"), "El limite debe ser un número entero mayor a 0"),
        (("0", "0", "10", "-1"), "El limite debe ser un número entero mayor a 0"),
    ],
)
def test_parametros_invalidos(caso, parametros, mensaje) -> None:
    with pytest.raises(ParametroCercaniaInvalidoError, match=f"^{mensaje}$"):
        caso.ejecutar(*parametros)


@pytest.mark.parametrize("bordes", [("90", "180"), ("-90", "-180")])
def test_los_extremos_de_rango_son_validos(caso, bordes) -> None:
    assert caso.ejecutar(*bordes, "1").success is False


def test_radio_decimal(caso) -> None:
    assert caso.ejecutar(*ARMENIA, "0.5").data.radio_km == 0.5


@pytest.mark.parametrize("metodo", ["destinos", "territorios"])
def test_falla_de_base_de_datos(destinos, territorios, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    if metodo == "destinos":
        destinos.listar_activos_con_coordenadas = caer
    else:
        territorios.obtener_municipio = caer

    with pytest.raises(PersistenciaDestinosCercanosError, match="^No fue posible consultar los destinos cercanos$"):
        ConsultarDestinosCercanosUseCase(destinos, territorios).ejecutar(*ARMENIA)


def test_datos_de_demostracion() -> None:
    destinos, territorios = InMemoryDestinoRepository(), InMemoryTerritorioRepository()
    CargarDestinosGeograficosUseCase(destinos, territorios).ejecutar()
    caso = ConsultarDestinosCercanosUseCase(destinos, territorios)

    cercanos = caso.ejecutar(*ARMENIA, 50).data.destinos
    assert [(d.id_destino, d.municipio, d.distancia_km) for d in cercanos] == [(22, "Salento", 24.4)]
    assert [d.id_destino for d in caso.ejecutar(*ARMENIA, 200).data.destinos] == [22, 23]
    # El 15 entra al registrar sus coordenadas en HU-12.
    destinos.actualizar_coordenadas(15, 4.6372, -75.5712)
    primero = caso.ejecutar(*ARMENIA, 50).data.destinos[0]
    assert (primero.id_destino, primero.distancia_km) == (15, 16.7)
