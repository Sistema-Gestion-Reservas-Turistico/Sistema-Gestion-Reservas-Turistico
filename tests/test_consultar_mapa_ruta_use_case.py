import pytest

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte, Vehiculo
from app.domain.exceptions.mapa_ruta import (
    IdentificadorRutaInvalidoError,
    PersistenciaMapaRutaError,
    ProveedorMapasNoDisponibleError,
    RutaNoAsignadaAlConductorError,
    RutaNoEncontradaError,
    RutaSinParadasSuficientesError,
)
from app.domain.interfaces.ruta_transporte import ProveedorMapas
from app.domain.models.mapa_ruta import TrazadoRuta
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_usuario_repository import (
    InMemoryUsuarioRepository,
)
from app.services.use_cases.cargar_rutas_transporte import (
    CORREO_CONDUCTOR_DEMO,
    CargarRutasTransporte,
)
from app.services.use_cases.consultar_mapa_ruta import ConsultarMapaRutaUseCase


CONDUCTOR = 7
OTRO_CONDUCTOR = 8


class MapasFijos(ProveedorMapas):
    def __init__(self) -> None:
        self.recibidas = None

    def trazar_ruta(self, paradas):
        self.recibidas = list(paradas)
        return TrazadoRuta(24.8, 45, "https://maps.example.com/?route=44")


@pytest.fixture
def rutas() -> InMemoryRutaTransporteRepository:
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(
        RutaTransporte(
            44,
            "Armenia - Salento",
            id_vehiculo=1,
            paradas=(
                ParadaRuta(3, "Sin coordenadas"),
                ParadaRuta(2, "Reserva Natural Demo", 4.6372, -75.5712),
                ParadaRuta(1, "Terminal de Armenia", 4.5339, -75.6811),
            ),
        )
    )
    repo.crear_si_no_existe(RutaTransporte(45, "Otra", id_vehiculo=2))
    repo.crear_si_no_existe(RutaTransporte(46, "Sin vehículo"))
    repo.crear_si_no_existe(
        RutaTransporte(
            47,
            "Una parada",
            id_vehiculo=1,
            paradas=(ParadaRuta(1, "A", 4.5, -75.6), ParadaRuta(2, "B")),
        )
    )
    return repo


@pytest.fixture
def vehiculos() -> InMemoryVehiculoRepository:
    repo = InMemoryVehiculoRepository()
    repo.crear_si_no_existe(Vehiculo(1, "TUR123", id_conductor=CONDUCTOR))
    repo.crear_si_no_existe(Vehiculo(2, "TUR456", id_conductor=OTRO_CONDUCTOR))
    return repo


@pytest.fixture
def mapas() -> MapasFijos:
    return MapasFijos()


@pytest.fixture
def caso(rutas, vehiculos, mapas) -> ConsultarMapaRutaUseCase:
    return ConsultarMapaRutaUseCase(rutas, vehiculos, mapas)


def test_devuelve_mapa_con_puntos_en_orden(caso, mapas) -> None:
    respuesta = caso.ejecutar("44", CONDUCTOR)

    assert respuesta.mensaje == "Consulta del mapa de la ruta exitosa"
    assert respuesta.success is True
    assert (respuesta.data.id_ruta, respuesta.data.nombre) == (44, "Armenia - Salento")
    assert (respuesta.data.distancia_km, respuesta.data.duracion_estimada_min) == (24.8, 45)
    assert [(p.orden, p.nombre) for p in respuesta.data.puntos] == [
        (1, "Terminal de Armenia"),
        (2, "Reserva Natural Demo"),
    ]
    assert respuesta.data.url_mapa == "https://maps.example.com/?route=44"
    # Al proveedor solo llegan las paradas con coordenadas, en orden.
    assert [p.orden for p in mapas.recibidas] == [1, 2]


@pytest.mark.parametrize("id_ruta", ["abc", "0", "-3", "4.5", "", " ", "４４", True, 0, -1])
def test_identificador_invalido(caso, id_ruta) -> None:
    with pytest.raises(IdentificadorRutaInvalidoError, match="^El identificador de la ruta no es válido$"):
        caso.ejecutar(id_ruta, CONDUCTOR)


def test_acepta_identificador_entero(caso) -> None:
    assert caso.ejecutar(44, CONDUCTOR).data.id_ruta == 44


def test_ruta_inexistente(caso) -> None:
    with pytest.raises(RutaNoEncontradaError, match="No existe una ruta con el identificador indicado"):
        caso.ejecutar("9999", CONDUCTOR)


@pytest.mark.parametrize(("id_ruta", "conductor"), [("45", CONDUCTOR), ("44", OTRO_CONDUCTOR), ("46", CONDUCTOR)])
def test_ruta_de_otro_conductor_o_sin_vehiculo(caso, id_ruta, conductor) -> None:
    with pytest.raises(RutaNoAsignadaAlConductorError):
        caso.ejecutar(id_ruta, conductor)


def test_ruta_con_menos_de_dos_paradas_con_coordenadas(caso, mapas) -> None:
    with pytest.raises(RutaSinParadasSuficientesError):
        caso.ejecutar("47", CONDUCTOR)
    assert mapas.recibidas is None  # no se consume el proveedor


@pytest.mark.parametrize("repositorio_caido", ["rutas", "vehiculos"])
def test_falla_de_base_de_datos(rutas, vehiculos, mapas, repositorio_caido) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")

    setattr(rutas if repositorio_caido == "rutas" else vehiculos, "obtener_por_id", caer)
    caso = ConsultarMapaRutaUseCase(rutas, vehiculos, mapas)

    with pytest.raises(PersistenciaMapaRutaError, match="^No fue posible consultar el mapa de la ruta$"):
        caso.ejecutar("44", CONDUCTOR)


@pytest.mark.parametrize("falla", [ProveedorMapasNoDisponibleError(), TimeoutError()])
def test_proveedor_de_mapas_caido(rutas, vehiculos, falla) -> None:
    class MapasCaidos(ProveedorMapas):
        def trazar_ruta(self, paradas):
            raise falla

    caso = ConsultarMapaRutaUseCase(rutas, vehiculos, MapasCaidos())
    with pytest.raises(ProveedorMapasNoDisponibleError) as error:
        caso.ejecutar("44", CONDUCTOR)
    assert str(error.value).startswith("No fue posible consultar el mapa de la ruta")
    assert "proveedor de mapas" in str(error.value)


def test_carga_inicial_es_idempotente_y_asigna_rutas_a_conductores() -> None:
    usuarios = InMemoryUsuarioRepository()
    vehiculos = InMemoryVehiculoRepository()
    rutas = InMemoryRutaTransporteRepository()
    carga = CargarRutasTransporte(usuarios, vehiculos, rutas)
    carga.ejecutar()
    carga.ejecutar()

    conductor = usuarios.buscar_por_correo(CORREO_CONDUCTOR_DEMO)
    assert conductor.rol == "Conductor"
    ruta = rutas.obtener_por_id(44)
    assert ruta.asignada_a(vehiculos.obtener_por_id(ruta.id_vehiculo), conductor.id)
    # Conductor demo, conductor otro y guía (HU-27): la segunda carga no duplica.
    assert usuarios.buscar_por_id(conductor.id + 3) is None
