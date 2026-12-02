import pytest

from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.exceptions.leyenda_ruta import PersistenciaLeyendaError
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError, RutaNoEncontradaError
from app.domain.models.leyenda_ruta import icono_de_tipo_parada
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_transporte import CargarParametrosTransporte
from app.services.use_cases.consultar_leyenda_ruta import ConsultarLeyendaRutaUseCase


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_PARADA de HU-02: ORIGEN, INTERMEDIA, ATRACTIVO y DESTINO."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosTransporte(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def rutas() -> InMemoryRutaTransporteRepository:
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", paradas=(
        ParadaRuta(3, "Mirador 2", tipo_parada="ATRACTIVO"),
        ParadaRuta(1, "Terminal de Armenia", tipo_parada="ORIGEN"),
        ParadaRuta(2, "Mirador de Salento", tipo_parada="ATRACTIVO"),
        ParadaRuta(4, "Parque", tipo_parada="DESTINO"),
    )))
    repo.crear_si_no_existe(RutaTransporte(46, "Con tipo sin ícono", paradas=(
        ParadaRuta(1, "Salida", tipo_parada="ORIGEN"),
        ParadaRuta(2, "Almuerzo", tipo_parada="DESCANSO_LARGO"),
    )))
    repo.crear_si_no_existe(RutaTransporte(50, "Sin paradas"))
    return repo


@pytest.fixture
def caso(rutas, valores) -> ConsultarLeyendaRutaUseCase:
    return ConsultarLeyendaRutaUseCase(rutas, valores)


# ── Leyenda sin tipos repetidos ─────────────────────────────────────────


def test_leyenda_con_un_elemento_por_tipo_presente(caso) -> None:
    respuesta = caso.ejecutar("44")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de leyenda de paradas exitosa"
    assert [(t.tipo_parada, t.nombre, t.icono) for t in respuesta.data.leyenda] == [
        ("ORIGEN", "Origen", "bus"),
        ("ATRACTIVO", "Atractivo turístico", "camara"),
        ("DESTINO", "Destino", "bandera"),
    ]


def test_cada_parada_en_orden_con_su_icono(caso) -> None:
    paradas = caso.ejecutar(44).data.paradas
    assert [(p.orden, p.nombre, p.tipo_parada, p.icono) for p in paradas] == [
        (1, "Terminal de Armenia", "ORIGEN", "bus"),
        (2, "Mirador de Salento", "ATRACTIVO", "camara"),
        (3, "Mirador 2", "ATRACTIVO", "camara"),
        (4, "Parque", "DESTINO", "bandera"),
    ]


def test_el_nombre_sale_de_parametros(caso, valores) -> None:
    origen = next(v for v in valores.listar("TIPO_PARADA") if v.codigo == "ORIGEN")
    valores.actualizar("TIPO_PARADA", origen.id, "Punto de salida", None, None)
    assert caso.ejecutar(44).data.leyenda[0].nombre == "Punto de salida"


# ── Ícono genérico ──────────────────────────────────────────────────────


def test_tipo_sin_icono_usa_el_generico(caso) -> None:
    respuesta = caso.ejecutar(46)
    assert [(t.tipo_parada, t.nombre, t.icono) for t in respuesta.data.leyenda] == [
        ("ORIGEN", "Origen", "bus"),
        ("DESCANSO_LARGO", "Descanso largo", "punto"),
    ]
    assert respuesta.data.paradas[1].icono == "punto"


@pytest.mark.parametrize(
    ("tipo", "icono"),
    [("ORIGEN", "bus"), ("intermedia", "parada"), ("ATRACTIVO", "camara"), ("DESTINO", "bandera"), ("VISITA", "punto")],
)
def test_icono_por_tipo(tipo, icono) -> None:
    assert icono_de_tipo_parada(tipo) == icono


# ── Ruta sin paradas, 400, 404 y 503 ────────────────────────────────────


def test_ruta_sin_paradas(caso) -> None:
    respuesta = caso.ejecutar(50)
    assert (respuesta.success, respuesta.mensaje) == (False, "La ruta no tiene paradas registradas")
    assert (respuesta.data.leyenda, respuesta.data.paradas) == ([], [])


def test_ruta_inexistente(caso) -> None:
    with pytest.raises(RutaNoEncontradaError, match="^No existe una ruta con el identificador indicado$"):
        caso.ejecutar(9999)


@pytest.mark.parametrize("id_ruta", ["abc", "0", "-5"])
def test_identificador_invalido(caso, id_ruta) -> None:
    with pytest.raises(IdentificadorRutaInvalidoError, match="^El identificador de la ruta no es válido$"):
        caso.ejecutar(id_ruta)


@pytest.mark.parametrize(("repositorio", "metodo"), [("rutas", "obtener_por_id"), ("valores", "listar")])
def test_falla_de_base_de_datos(rutas, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"rutas": rutas, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaLeyendaError, match="^No fue posible consultar la leyenda de la ruta$"):
        ConsultarLeyendaRutaUseCase(rutas, valores).ejecutar(44)
