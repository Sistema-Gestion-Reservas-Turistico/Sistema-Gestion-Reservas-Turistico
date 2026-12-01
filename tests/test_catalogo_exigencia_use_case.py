from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.destino import Destino
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.exceptions.catalogo_paquetes import (
    CategoriaCatalogoInexistenteError,
    NivelExigenciaInexistenteError,
    PersistenciaCatalogoPaquetesError,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.consultar_catalogo_paquetes import (
    ConsultarCatalogoPaquetesUseCase,
)


BASE = PaqueteTuristico(
    id_paquete=1,
    nombre="Base",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 2, 5),
    fecha_fin=date(2027, 2, 8),
    cupo_maximo=30,
    condiciones="",
    estado="PUBLICADO",
    precio=23205000,
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """NIVEL_EXIGENCIA: BAJO, MEDIO y ALTO. TIPO_TURISMO: AVENTURA, ECOTURISMO..."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    repo = InMemoryPaqueteTuristicoRepository()
    for paquete in (
        replace(BASE, id_paquete=301, nombre="Aventura media"),
        replace(BASE, id_paquete=302, nombre="Gastro baja", categoria="GASTRONOMICO", nivel_exigencia="BAJO",
                fecha_inicio=date(2027, 5, 14), fecha_fin=date(2027, 5, 16)),
        replace(BASE, id_paquete=304, nombre="Eco media", categoria="ECOTURISMO",
                fecha_inicio=date(2027, 3, 1), fecha_fin=date(2027, 3, 3)),
        replace(BASE, id_paquete=303, nombre="Borrador alto", nivel_exigencia="ALTO", estado="BORRADOR"),
    ):
        repo.crear_si_no_existe(paquete)
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(15, "Reserva Natural Demo", 63690))
    return repo


@pytest.fixture
def caso(paquetes, destinos, valores) -> ConsultarCatalogoPaquetesUseCase:
    return ConsultarCatalogoPaquetesUseCase(paquetes, destinos, valores)


def ids(respuesta) -> list[int]:
    return [p.id_paquete for p in respuesta.data.paquetes]


# ── Filtro por nivel ────────────────────────────────────────────────────


def test_filtra_por_nivel(caso) -> None:
    respuesta = caso.ejecutar(nivel_exigencia="MEDIO")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta del catálogo por exigencia física exitosa"
    assert (respuesta.data.nivel_exigencia, respuesta.data.categoria, respuesta.data.total) == ("MEDIO", None, 2)
    assert ids(respuesta) == [301, 304]  # por fecha de inicio
    assert all(p.nivel_exigencia == "MEDIO" for p in respuesta.data.paquetes)


def test_normaliza_el_nivel_al_codigo_registrado(caso) -> None:
    assert caso.ejecutar(nivel_exigencia=" bajo ").data.nivel_exigencia == "BAJO"


def test_nivel_sin_paquetes_publicados(caso) -> None:
    respuesta = caso.ejecutar(nivel_exigencia="ALTO")  # el único ALTO está en BORRADOR

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen paquetes publicados para el nivel de exigencia indicado"
    assert (respuesta.data.nivel_exigencia, respuesta.data.total, respuesta.data.paquetes) == ("ALTO", 0, [])


# ── Combinación con la categoría (HU-51) ────────────────────────────────


def test_combina_categoria_y_nivel(caso) -> None:
    respuesta = caso.ejecutar(categoria="ECOTURISMO", nivel_exigencia="MEDIO")
    assert (respuesta.data.categoria, respuesta.data.nivel_exigencia) == ("ECOTURISMO", "MEDIO")
    assert ids(respuesta) == [304]


def test_combinacion_sin_resultados(caso) -> None:
    respuesta = caso.ejecutar(categoria="GASTRONOMICO", nivel_exigencia="MEDIO")
    assert respuesta.success is False
    assert respuesta.mensaje == "No existen paquetes publicados para la categoría y el nivel de exigencia indicados"


def test_sin_nivel_se_comporta_como_hu51(caso) -> None:
    respuesta = caso.ejecutar(categoria="AVENTURA")
    assert respuesta.mensaje == "Consulta del catálogo de paquetes exitosa"
    assert respuesta.data.nivel_exigencia is None
    assert ids(respuesta) == [301]


@pytest.mark.parametrize("nivel", [None, "", "  "])
def test_nivel_vacio_no_filtra(caso, nivel) -> None:
    assert ids(caso.ejecutar(nivel_exigencia=nivel)) == [301, 304, 302]


# ── Validación contra parámetros ────────────────────────────────────────


@pytest.mark.parametrize("nivel", ["EXTREMA", "MEDIA", "ALTA"])
def test_nivel_inexistente(caso, nivel) -> None:
    with pytest.raises(
        NivelExigenciaInexistenteError,
        match="^El nivel de exigencia indicado no existe en el catálogo de parámetros$",
    ):
        caso.ejecutar(nivel_exigencia=nivel)


def test_nivel_inactivo_se_trata_como_inexistente(caso, valores) -> None:
    medio = next(v for v in valores.listar("NIVEL_EXIGENCIA") if v.codigo == "MEDIO")
    valores.actualizar_estado("NIVEL_EXIGENCIA", medio.id, False)
    with pytest.raises(NivelExigenciaInexistenteError):
        caso.ejecutar(nivel_exigencia="MEDIO")


def test_categoria_invalida_con_nivel_valido(caso) -> None:
    with pytest.raises(CategoriaCatalogoInexistenteError):
        caso.ejecutar(categoria="SUBMARINO", nivel_exigencia="MEDIO")


# ── 503 con el mensaje según el filtro ──────────────────────────────────


@pytest.mark.parametrize(
    ("nivel", "mensaje"),
    [
        ("MEDIO", "No fue posible consultar los paquetes por exigencia física"),
        (None, "No fue posible consultar el catálogo de paquetes"),
    ],
)
def test_falla_de_base_de_datos(paquetes, destinos, valores, nivel, mensaje) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    paquetes.listar = caer

    with pytest.raises(PersistenciaCatalogoPaquetesError, match=f"^{mensaje}$"):
        ConsultarCatalogoPaquetesUseCase(paquetes, destinos, valores).ejecutar(nivel_exigencia=nivel)


def test_falla_al_leer_los_niveles(paquetes, destinos, valores) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    valores.listar_activos = caer

    with pytest.raises(PersistenciaCatalogoPaquetesError, match="exigencia física"):
        ConsultarCatalogoPaquetesUseCase(paquetes, destinos, valores).ejecutar(nivel_exigencia="MEDIO")
