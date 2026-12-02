from datetime import date

import pytest

from app.domain.entities.reserva import Reserva
from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.exceptions.punto_abordaje import (
    IdentificadorReservaInvalidoError,
    PersistenciaAbordajeError,
    ProveedorMapaAbordajeError,
    PuntoAbordajeNoDefinidoError,
    ReservaCanceladaAbordajeError,
    ReservaClienteNoEncontradaError,
)
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.use_cases.cargar_paquetes_demostracion import CargarPaquetesDemostracion
from app.services.use_cases.cargar_vinculos_demostracion import CargarVinculosDemostracion
from app.services.use_cases.consultar_punto_abordaje import ConsultarPuntoAbordajeUseCase


CLIENTE, OTRO = 5, 6
INICIO, FIN = date(2027, 2, 5), date(2027, 2, 8)
TERMINAL = ParadaRuta(1, "Terminal de Armenia", 4.5339, -75.6811, "ORIGEN", "07:00", es_punto_abordaje=True)


class MapaFijo(ProveedorMapaDestino):
    def __init__(self, falla: Exception | None = None) -> None:
        self.falla = falla
        self.consultas = []

    def generar_url_mapa(self, latitud, longitud):
        self.consultas.append((latitud, longitud))
        if self.falla:
            raise self.falla
        return f"https://maps.example.com/?q={latitud},{longitud}"


@pytest.fixture
def reservas() -> InMemoryReservaRepository:
    repo = InMemoryReservaRepository()
    repo.crear_si_no_existe(Reserva(9001, CLIENTE, 301))
    repo.crear_si_no_existe(Reserva(9002, CLIENTE, 302, estado_reserva="PAGADA"))   # paquete sin ruta
    repo.crear_si_no_existe(Reserva(9003, CLIENTE, 301, estado_reserva="CANCELADA"))
    repo.crear_si_no_existe(Reserva(9004, OTRO, 301))
    repo.crear_si_no_existe(Reserva(9005, CLIENTE, 305))                             # ruta sin abordaje
    repo.crear_si_no_existe(Reserva(9006, CLIENTE, 306))                             # varios abordajes
    return repo


@pytest.fixture
def rutas() -> InMemoryRutaTransporteRepository:
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        ParadaRuta(2, "Reserva Natural Demo", 4.6372, -75.5712, "ATRACTIVO", "07:45"),
        TERMINAL,
    )))
    repo.crear_si_no_existe(RutaTransporte(46, "Sin abordaje", paradas=(
        ParadaRuta(1, "Sin coordenadas", tipo_parada="ORIGEN", hora_programada="06:00", es_punto_abordaje=True),
        ParadaRuta(2, "Destino", 4.6, -75.6, "DESTINO", "08:00"),
    )))
    repo.crear_si_no_existe(RutaTransporte(47, "Dos abordajes", paradas=(
        ParadaRuta(1, "Segundo abordaje", 4.60, -75.60, "INTERMEDIA", "08:15", es_punto_abordaje=True),
        ParadaRuta(2, "Primer abordaje", 4.55, -75.65, "ORIGEN", "06:45", es_punto_abordaje=True),
    )))
    return repo


@pytest.fixture
def vinculos() -> InMemoryVinculoTransporteRepository:
    repo = InMemoryVinculoTransporteRepository()
    repo.crear(VinculoTransporte(0, 301, 44, 18, INICIO, FIN))
    repo.crear(VinculoTransporte(0, 305, 46, 19, INICIO, FIN))
    repo.crear(VinculoTransporte(0, 306, 47, 20, INICIO, FIN))
    return repo


@pytest.fixture
def mapas() -> MapaFijo:
    return MapaFijo()


@pytest.fixture
def caso(reservas, vinculos, rutas, mapas) -> ConsultarPuntoAbordajeUseCase:
    return ConsultarPuntoAbordajeUseCase(reservas, vinculos, rutas, mapas)


# ── Resolución del punto de abordaje desde la ruta ──────────────────────


def test_punto_de_abordaje_de_la_reserva(caso, mapas) -> None:
    respuesta = caso.ejecutar("9001", CLIENTE)

    assert respuesta.mensaje == "Consulta del punto de abordaje exitosa"
    d = respuesta.data
    assert (d.id_reserva, d.nombre_punto, d.latitud, d.longitud) == (9001, "Terminal de Armenia", 4.5339, -75.6811)
    assert (d.fecha_abordaje, d.hora_abordaje) == ("2027-02-05", "07:00")
    assert d.url_mapa == "https://maps.example.com/?q=4.5339,-75.6811"
    assert mapas.consultas == [(4.5339, -75.6811)]  # se envían las coordenadas del punto


def test_con_varios_puntos_de_abordaje_se_toma_el_primero_en_el_tiempo(caso) -> None:
    d = caso.ejecutar(9006, CLIENTE).data
    assert (d.nombre_punto, d.hora_abordaje) == ("Primer abordaje", "06:45")


@pytest.mark.parametrize("id_reserva", [9002, 9005])  # paquete sin ruta; abordaje sin coordenadas
def test_sin_punto_de_abordaje_definido(caso, id_reserva) -> None:
    with pytest.raises(PuntoAbordajeNoDefinidoError, match="^La reserva aún no tiene un punto de abordaje definido$"):
        caso.ejecutar(id_reserva, CLIENTE)


def test_reserva_cancelada(caso) -> None:
    with pytest.raises(ReservaCanceladaAbordajeError):
        caso.ejecutar(9003, CLIENTE)


# ── Propiedad de la reserva ─────────────────────────────────────────────


@pytest.mark.parametrize("id_reserva", [9999, 9004])
def test_reserva_inexistente_o_ajena(caso, id_reserva) -> None:
    with pytest.raises(
        ReservaClienteNoEncontradaError,
        match="^No existe una reserva del cliente con el identificador indicado$",
    ):
        caso.ejecutar(id_reserva, CLIENTE)


@pytest.mark.parametrize("id_reserva", ["abc", "0", "-1", True])
def test_identificador_invalido(caso, id_reserva) -> None:
    with pytest.raises(IdentificadorReservaInvalidoError, match="^El identificador de la reserva no es válido$"):
        caso.ejecutar(id_reserva, CLIENTE)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("reservas", "obtener_por_id"), ("vinculos", "listar_por_paquete"), ("rutas", "obtener_por_id")],
)
def test_falla_de_base_de_datos(reservas, vinculos, rutas, mapas, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"reservas": reservas, "vinculos": vinculos, "rutas": rutas}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaAbordajeError, match="^No fue posible consultar el punto de abordaje$"):
        ConsultarPuntoAbordajeUseCase(reservas, vinculos, rutas, mapas).ejecutar(9001, CLIENTE)


@pytest.mark.parametrize("falla", [ProveedorMapaDestinoNoDisponibleError(), TimeoutError()])
def test_api_google_maps_caida(reservas, vinculos, rutas, falla) -> None:
    caso = ConsultarPuntoAbordajeUseCase(reservas, vinculos, rutas, MapaFijo(falla=falla))
    with pytest.raises(
        ProveedorMapaAbordajeError,
        match="^No fue posible consultar el punto de abordaje: el proveedor de mapas no responde$",
    ):
        caso.ejecutar(9001, CLIENTE)


# ── Datos de demostración ───────────────────────────────────────────────


def test_vinculo_de_demostracion(reservas, mapas) -> None:
    from app.repositories.adapters.in_memory_usuario_repository import InMemoryUsuarioRepository
    from app.repositories.adapters.in_memory_ruta_transporte_repository import InMemoryVehiculoRepository
    from app.services.use_cases.cargar_rutas_transporte import CargarRutasTransporte

    paquetes, vinculos, rutas = (
        InMemoryPaqueteTuristicoRepository(), InMemoryVinculoTransporteRepository(), InMemoryRutaTransporteRepository(),
    )
    CargarPaquetesDemostracion(paquetes).ejecutar()
    CargarRutasTransporte(InMemoryUsuarioRepository(), InMemoryVehiculoRepository(), rutas).ejecutar()
    CargarVinculosDemostracion(paquetes, vinculos).ejecutar()
    CargarVinculosDemostracion(paquetes, vinculos).ejecutar()  # idempotente

    assert len(vinculos.listar_por_paquete(301)) == 1
    d = ConsultarPuntoAbordajeUseCase(reservas, vinculos, rutas, mapas).ejecutar(9001, CLIENTE).data
    assert (d.nombre_punto, d.hora_abordaje, d.fecha_abordaje) == ("Terminal de Armenia", "07:00", "2027-04-09")
