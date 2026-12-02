import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.exceptions.mapa_alojamiento import (
    PersistenciaMapaAlojamientoError,
    ProveedorMapaAlojamientoNoDisponibleError,
)
from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.repositories.adapters.google_maps_mapa_destino import MapaDestinoLocal
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.services.use_cases.consultar_mapa_alojamiento import ConsultarMapaAlojamientoUseCase


HABITACIONES = (HabitacionAlojamiento("DOBLE", 10, 2, 180000.0),)


class Municipio:
    def __init__(self, habilitado: bool) -> None:
        self.habilitado = habilitado


class Territorios:
    """63001 habilitado; 63999 deshabilitado."""

    def obtener_jerarquia_municipio(self, id_municipio):
        return (Municipio(id_municipio != 63999), None, None)


class MapasEspia(ProveedorMapaDestino):
    def __init__(self) -> None:
        self.llamadas: list[tuple[float, float]] = []

    def generar_url_mapa(self, latitud, longitud):
        self.llamadas.append((latitud, longitud))
        return f"https://maps.example.com/?q={latitud:.4f},{longitud:.4f}"


class Entorno:
    def __init__(self) -> None:
        self.alojamientos = InMemoryAlojamientoRepository()
        for alojamiento in (
            Alojamiento(27, "Hotel Aliado Central", "Calle 1", 63001, HABITACIONES, latitud=4.535, longitud=-75.6757),
            Alojamiento(28, "Hostal Sin Mapa", "Calle 2", 63001, HABITACIONES),
            Alojamiento(29, "Hotel Inactivo", "Calle 3", 63001, HABITACIONES, latitud=4.5, longitud=-75.6, estado="INACTIVO"),
            Alojamiento(30, "Hotel Municipio Cerrado", "Calle 4", 63999, HABITACIONES, latitud=4.5, longitud=-75.6),
        ):
            self.alojamientos.crear_si_no_existe(alojamiento)
        self.territorios = Territorios()
        self.mapas = MapasEspia()

    def consultar(self, id_alojamiento=27):
        return ConsultarMapaAlojamientoUseCase(self.alojamientos, self.territorios, self.mapas).ejecutar(id_alojamiento)


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


# ── Con y sin coordenadas ───────────────────────────────────────────────


def test_hotel_con_coordenadas(entorno) -> None:
    respuesta = entorno.consultar()
    data = respuesta.data

    assert (respuesta.success, respuesta.mensaje) == (True, "Consulta de mapa del alojamiento exitosa")
    assert (data.id_alojamiento, data.nombre) == (27, "Hotel Aliado Central")
    assert (data.coordenadas.latitud, data.coordenadas.longitud) == (4.535, -75.6757)
    assert data.url_mapa == "https://maps.example.com/?q=4.5350,-75.6757"
    assert entorno.mapas.llamadas == [(4.535, -75.6757)]


def test_alojamiento_sin_coordenadas_no_llama_al_proveedor(entorno) -> None:
    respuesta = entorno.consultar(28)

    assert (respuesta.success, respuesta.mensaje) == (False, "El alojamiento no tiene coordenadas registradas")
    assert (respuesta.data.id_alojamiento, respuesta.data.nombre, respuesta.data.coordenadas, respuesta.data.url_mapa) == (
        28, "Hostal Sin Mapa", None, None,
    )
    assert entorno.mapas.llamadas == []


def test_adaptador_local_usa_google_maps_publico(entorno) -> None:
    entorno.mapas = MapaDestinoLocal()
    assert entorno.consultar().data.url_mapa == "https://www.google.com/maps?q=4.535,-75.6757"


def test_identificador_en_texto(entorno) -> None:
    assert entorno.consultar(" 27 ").data.id_alojamiento == 27


# ── Errores ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_alojamiento", [9999, 29, 30])
def test_inexistente_inactivo_o_en_municipio_deshabilitado(entorno, id_alojamiento) -> None:
    with pytest.raises(AlojamientoActivoNoEncontradoError, match="No existe un alojamiento activo"):
        entorno.consultar(id_alojamiento)
    assert entorno.mapas.llamadas == []


@pytest.mark.parametrize("id_alojamiento", ["abc", "0", "-1", "2.5", True])
def test_identificador_invalido(entorno, id_alojamiento) -> None:
    with pytest.raises(IdentificadorAlojamientoInvalidoError, match="El identificador del alojamiento no es válido"):
        entorno.consultar(id_alojamiento)


def test_falla_de_base_de_datos(entorno) -> None:
    class Caido(InMemoryAlojamientoRepository):
        def obtener_por_id(self, id_alojamiento):
            raise ConnectionError("BD no disponible")

    entorno.alojamientos = Caido()
    with pytest.raises(PersistenciaMapaAlojamientoError) as error:
        entorno.consultar()
    assert str(error.value) == "No fue posible consultar el mapa del alojamiento"


@pytest.mark.parametrize("falla", [ProveedorMapaDestinoNoDisponibleError(), TimeoutError("sin respuesta")])
def test_api_google_maps_no_responde(entorno, falla) -> None:
    class Caido(ProveedorMapaDestino):
        def generar_url_mapa(self, latitud, longitud):
            raise falla

    entorno.mapas = Caido()
    with pytest.raises(ProveedorMapaAlojamientoNoDisponibleError) as error:
        entorno.consultar()
    assert str(error.value) == "No fue posible consultar el mapa del alojamiento: el proveedor de mapas no responde"
