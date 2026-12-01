import io
import json
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

import pytest

from app.domain.entities.destino import Destino
from app.domain.exceptions.ficha_destino import (
    DestinoActivoNoEncontradoError,
    IdentificadorDestinoInvalidoError,
)
from app.domain.exceptions.mapa_destino import (
    PersistenciaMapaDestinoError,
    ProveedorMapaDestinoNoDisponibleError,
)
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.repositories.adapters.google_maps_mapa_destino import (
    GoogleMapsMapaDestino,
    MapaDestinoLocal,
    construir_url_mapa_punto,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.services.use_cases.consultar_mapa_destino import ConsultarMapaDestinoUseCase


class MapaFijo(ProveedorMapaDestino):
    """API_GoogleMaps simulada que registra las consultas."""

    def __init__(self, falla: Exception | None = None) -> None:
        self.falla = falla
        self.consultas = []

    def generar_url_mapa(self, latitud, longitud):
        self.consultas.append((latitud, longitud))
        if self.falla:
            raise self.falla
        return f"https://mapa.test/?q={latitud},{longitud}"


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(15, "Reserva Natural Demo", 63690, latitud=4.6372, longitud=-75.5712, estado_coordenadas="REGISTRADAS"))
    repo.crear_si_no_existe(Destino(17, "Sin coordenadas", 63690))
    repo.crear_si_no_existe(Destino(16, "Inactivo", 63690, latitud=4.6, longitud=-75.5, activo=False))
    return repo


@pytest.fixture
def mapas() -> MapaFijo:
    return MapaFijo()


@pytest.fixture
def caso(destinos, mapas) -> ConsultarMapaDestinoUseCase:
    return ConsultarMapaDestinoUseCase(destinos, mapas)


# ── Armado de la respuesta con y sin coordenadas ────────────────────────


def test_con_coordenadas_genera_el_mapa(caso, mapas) -> None:
    respuesta = caso.ejecutar("15")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de mapa del destino exitosa"
    data = respuesta.data
    assert (data.id_destino, data.nombre) == (15, "Reserva Natural Demo")
    assert (data.coordenadas.latitud, data.coordenadas.longitud) == (4.6372, -75.5712)
    assert data.url_mapa == "https://mapa.test/?q=4.6372,-75.5712"
    assert mapas.consultas == [(4.6372, -75.5712)]  # se envían las coordenadas de HU-12


def test_sin_coordenadas_no_consulta_al_proveedor(caso, mapas) -> None:
    respuesta = caso.ejecutar(17)

    assert respuesta.success is False
    assert respuesta.mensaje == "El destino no tiene coordenadas registradas"
    assert (respuesta.data.id_destino, respuesta.data.nombre) == (17, "Sin coordenadas")
    assert (respuesta.data.coordenadas, respuesta.data.url_mapa) == (None, None)
    assert mapas.consultas == []


def test_usa_las_coordenadas_registradas_despues_en_hu12(caso, destinos) -> None:
    destinos.actualizar_coordenadas(17, 4.70, -75.60)
    assert caso.ejecutar(17).data.url_mapa == "https://mapa.test/?q=4.7,-75.6"


# ── 400 / 404 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_destino", ["abc", "0", "-3", ""])
def test_identificador_invalido(caso, id_destino) -> None:
    with pytest.raises(IdentificadorDestinoInvalidoError, match="^El identificador del destino no es válido$"):
        caso.ejecutar(id_destino)


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo(caso, id_destino) -> None:
    with pytest.raises(DestinoActivoNoEncontradoError):
        caso.ejecutar(id_destino)


# ── 503 ─────────────────────────────────────────────────────────────────


def test_falla_de_base_de_datos(destinos, mapas) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    destinos.obtener_por_id = caer

    with pytest.raises(PersistenciaMapaDestinoError, match="^No fue posible consultar el mapa del destino$"):
        ConsultarMapaDestinoUseCase(destinos, mapas).ejecutar(15)


@pytest.mark.parametrize("falla", [ProveedorMapaDestinoNoDisponibleError(), TimeoutError()])
def test_proveedor_de_mapas_caido(destinos, falla) -> None:
    caso = ConsultarMapaDestinoUseCase(destinos, MapaFijo(falla=falla))
    with pytest.raises(
        ProveedorMapaDestinoNoDisponibleError,
        match="^No fue posible consultar el mapa del destino: el proveedor de mapas no responde$",
    ):
        caso.ejecutar(15)


# ── Adaptadores de API_GoogleMaps ───────────────────────────────────────


def test_url_del_mapa_con_el_formato_de_la_historia() -> None:
    assert construir_url_mapa_punto(4.6372, -75.5712) == "https://www.google.com/maps?q=4.6372,-75.5712"


def test_adaptador_local_no_llama_a_nadie() -> None:
    assert MapaDestinoLocal().generar_url_mapa(4.6372, -75.5712) == (
        "https://www.google.com/maps?q=4.6372,-75.5712"
    )


def respuesta_google(cuerpo: dict):
    return io.BytesIO(json.dumps(cuerpo).encode("utf-8"))


@pytest.mark.parametrize("estado", ["OK", "ZERO_RESULTS"])
def test_google_envia_latitud_longitud_y_llave_solo_hacia_google(estado) -> None:
    enviadas = []

    def abrir_url(solicitud, timeout):
        enviadas.append((solicitud, timeout))
        return respuesta_google({"status": estado, "results": []})

    url = GoogleMapsMapaDestino("llave-secreta", 3, abrir_url=abrir_url).generar_url_mapa(4.6372, -75.5712)

    solicitud, timeout = enviadas[0]
    consulta = parse_qs(urlparse(solicitud.full_url).query)
    assert solicitud.full_url.startswith("https://maps.googleapis.com/maps/api/geocode/json")
    assert consulta["latlng"] == ["4.6372,-75.5712"]
    assert consulta["key"] == ["llave-secreta"]
    assert timeout == 3
    # La llave nunca llega al frontend.
    assert url == "https://www.google.com/maps?q=4.6372,-75.5712"
    assert "llave" not in url


@pytest.mark.parametrize("estado", ["REQUEST_DENIED", "OVER_QUERY_LIMIT", "UNKNOWN_ERROR"])
def test_google_con_estado_de_error(estado) -> None:
    proveedor = GoogleMapsMapaDestino("llave", abrir_url=lambda *_ , **__: respuesta_google({"status": estado}))
    with pytest.raises(ProveedorMapaDestinoNoDisponibleError):
        proveedor.generar_url_mapa(4.6, -75.5)


@pytest.mark.parametrize(
    "falla",
    [
        TimeoutError(),
        URLError("sin red"),
        HTTPError("https://maps.googleapis.com", 500, "error", {}, None),
    ],
)
def test_google_que_no_responde(falla) -> None:
    def abrir_url(solicitud, timeout):
        raise falla

    with pytest.raises(ProveedorMapaDestinoNoDisponibleError):
        GoogleMapsMapaDestino("llave", abrir_url=abrir_url).generar_url_mapa(4.6, -75.5)


def test_google_con_respuesta_invalida() -> None:
    proveedor = GoogleMapsMapaDestino("llave", abrir_url=lambda *_, **__: io.BytesIO(b"<html>"))
    with pytest.raises(ProveedorMapaDestinoNoDisponibleError):
        proveedor.generar_url_mapa(4.6, -75.5)
