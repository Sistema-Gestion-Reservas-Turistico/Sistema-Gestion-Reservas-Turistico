import io
import json
from urllib.error import URLError

import pytest

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte, Vehiculo
from app.domain.exceptions.mapa_ruta import ProveedorMapasNoDisponibleError
from app.repositories.adapters.estimador_local_proveedor_mapas import (
    EstimadorLocalProveedorMapas,
)
from app.repositories.adapters.google_maps_proveedor_mapas import (
    URL_ROUTES_API,
    GoogleMapsProveedorMapas,
    construir_url_mapa,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)


ARMENIA = ParadaRuta(1, "Terminal de Armenia", 4.5339, -75.6811)
RESERVA = ParadaRuta(2, "Reserva Natural Demo", 4.6372, -75.5712)
SALENTO = ParadaRuta(3, "Salento", 4.6378, -75.5703)


# ── Armado de los puntos: orden y filtro de paradas sin coordenadas ─────


def test_paradas_para_mapa_ordena_por_orden_y_quita_las_sin_coordenadas() -> None:
    ruta = RutaTransporte(
        id_ruta=44,
        nombre="Armenia - Salento",
        paradas=(
            SALENTO,
            ParadaRuta(4, "Sin coordenadas"),
            ParadaRuta(5, "Solo latitud", latitud=4.6),
            ARMENIA,
            RESERVA,
        ),
    )
    assert [p.orden for p in ruta.paradas_para_mapa()] == [1, 2, 3]


def test_ruta_sin_paradas_con_coordenadas_devuelve_lista_vacia() -> None:
    ruta = RutaTransporte(44, "Ruta", paradas=(ParadaRuta(1, "A"), ParadaRuta(2, "B")))
    assert ruta.paradas_para_mapa() == []


def test_asignacion_requiere_vehiculo_de_la_ruta_y_del_conductor() -> None:
    ruta = RutaTransporte(44, "Ruta", id_vehiculo=1)
    assert ruta.asignada_a(Vehiculo(1, "TUR123", id_conductor=7), 7)
    assert not ruta.asignada_a(Vehiculo(1, "TUR123", id_conductor=8), 7)
    assert not ruta.asignada_a(Vehiculo(2, "TUR456", id_conductor=7), 7)
    assert not ruta.asignada_a(None, 7)
    assert not RutaTransporte(45, "Sin vehículo").asignada_a(
        Vehiculo(1, "TUR123", id_conductor=7), 7
    )


def test_repositorio_en_memoria_no_sobrescribe_rutas() -> None:
    repo = InMemoryRutaTransporteRepository()
    original = repo.crear_si_no_existe(RutaTransporte(44, "Original"))
    assert repo.crear_si_no_existe(RutaTransporte(44, "Otra")) is original
    assert repo.obtener_por_id(44).nombre == "Original"
    assert repo.obtener_por_id(9999) is None


# ── URL del mapa ────────────────────────────────────────────────────────


def test_url_mapa_incluye_origen_destino_y_paradas_intermedias() -> None:
    url = construir_url_mapa([ARMENIA, RESERVA, SALENTO])
    assert url.startswith("https://www.google.com/maps/dir/?api=1")
    assert "origin=4.5339%2C-75.6811" in url
    assert "destination=4.6378%2C-75.5703" in url
    assert "waypoints=4.6372%2C-75.5712" in url
    assert "key" not in url.casefold()


def test_url_mapa_sin_intermedias_no_tiene_waypoints() -> None:
    assert "waypoints" not in construir_url_mapa([ARMENIA, RESERVA])


# ── Estimador local ─────────────────────────────────────────────────────


def test_estimador_local_calcula_distancia_y_duracion() -> None:
    trazado = EstimadorLocalProveedorMapas().trazar_ruta([ARMENIA, RESERVA])
    assert 20 < trazado.distancia_km < 30
    assert isinstance(trazado.duracion_estimada_min, int)
    assert trazado.duracion_estimada_min > 0
    assert trazado.url_mapa == construir_url_mapa([ARMENIA, RESERVA])


# ── Adaptador de Google Maps con un transporte simulado ─────────────────


class RespuestaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def test_google_maps_envia_llave_en_cabecera_y_convierte_la_respuesta() -> None:
    enviadas = []

    def abrir_url(solicitud, timeout):
        enviadas.append((solicitud, timeout))
        cuerpo = {"routes": [{"distanceMeters": 24830, "duration": "2690s"}]}
        return RespuestaFalsa(json.dumps(cuerpo).encode())

    proveedor = GoogleMapsProveedorMapas("llave-secreta", 3, abrir_url=abrir_url)
    trazado = proveedor.trazar_ruta([ARMENIA, RESERVA, SALENTO])

    assert (trazado.distancia_km, trazado.duracion_estimada_min) == (24.8, 45)
    assert "llave-secreta" not in trazado.url_mapa
    solicitud, timeout = enviadas[0]
    assert (solicitud.full_url, solicitud.get_method(), timeout) == (URL_ROUTES_API, "POST", 3)
    assert solicitud.get_header("X-goog-api-key") == "llave-secreta"
    cuerpo = json.loads(solicitud.data)
    assert cuerpo["origin"]["location"]["latLng"] == {"latitude": 4.5339, "longitude": -75.6811}
    assert len(cuerpo["intermediates"]) == 1


@pytest.mark.parametrize(
    "falla",
    [
        URLError("sin red"),
        TimeoutError(),
        b"no es json",
        b'{"routes": []}',
        b'{"error": {"code": 403}}',
    ],
)
def test_google_maps_que_no_responde_lanza_error_de_proveedor(falla) -> None:
    def abrir_url(solicitud, timeout):
        if isinstance(falla, Exception):
            raise falla
        return RespuestaFalsa(falla)

    proveedor = GoogleMapsProveedorMapas("llave", abrir_url=abrir_url)
    with pytest.raises(ProveedorMapasNoDisponibleError):
        proveedor.trazar_ruta([ARMENIA, RESERVA])
