import pytest

from app.domain.entities.restricciones_categoria import RestriccionesCategoria
from app.domain.exceptions.catalogo_paquetes import CategoriaCatalogoInexistenteError
from app.domain.exceptions.restricciones_categoria import (
    FormatoCategoriaInvalidoError,
    PersistenciaRestriccionesError,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_restricciones_categoria_repository import (
    InMemoryRestriccionesCategoriaRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.cargar_restricciones_demostracion import (
    CargarRestriccionesDemostracion,
)
from app.services.use_cases.consultar_restricciones_categoria import (
    ConsultarRestriccionesCategoriaUseCase,
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_TURISMO: AVENTURA, ECOTURISMO, CULTURAL y GASTRONOMICO activos."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def restricciones() -> InMemoryRestriccionesCategoriaRepository:
    repo = InMemoryRestriccionesCategoriaRepository()
    repo.guardar_si_no_existe(RestriccionesCategoria(
        "AVENTURA", 12, 65,
        ("No apto para personas con problemas cardíacos", "Se requiere buena condición física"),
    ))
    # Restricciones sin rango de edad definido.
    repo.guardar_si_no_existe(RestriccionesCategoria("CULTURAL", restricciones=("Recorrido a pie de 3 horas",)))
    # Rango de edad pero sin restricciones.
    repo.guardar_si_no_existe(RestriccionesCategoria("GASTRONOMICO", edad_minima=18))
    return repo


@pytest.fixture
def caso(restricciones, valores) -> ConsultarRestriccionesCategoriaUseCase:
    return ConsultarRestriccionesCategoriaUseCase(restricciones, valores)


# ── Restricciones y rango de edad ───────────────────────────────────────


def test_restricciones_con_rango_de_edad(caso) -> None:
    respuesta = caso.ejecutar("AVENTURA")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de restricciones exitosa"
    data = respuesta.data
    assert (data.categoria, data.edad_minima, data.edad_maxima_sugerida) == ("AVENTURA", 12, 65)
    assert data.restricciones == [
        "No apto para personas con problemas cardíacos",
        "Se requiere buena condición física",
    ]


def test_rango_de_edad_nulo(caso) -> None:
    data = caso.ejecutar("CULTURAL").data
    assert (data.edad_minima, data.edad_maxima_sugerida) == (None, None)
    assert data.restricciones == ["Recorrido a pie de 3 horas"]


@pytest.mark.parametrize(
    ("categoria", "edades"),
    [("ECOTURISMO", (None, None)), ("GASTRONOMICO", (18, None))],
)
def test_categoria_sin_restricciones(caso, categoria, edades) -> None:
    respuesta = caso.ejecutar(categoria)

    assert respuesta.success is False
    assert respuesta.mensaje == "La categoría no tiene restricciones registradas"
    assert respuesta.data.restricciones == []
    assert (respuesta.data.edad_minima, respuesta.data.edad_maxima_sugerida) == edades


# ── Validación de formato ───────────────────────────────────────────────


@pytest.mark.parametrize(
    "categoria",
    ["aventura-extrema", "aventura", "Aventura", "AVENTURA EXTREMA", "AVENTURA-X", "ÑANDÚ", "", "AVEN TURA"],
)
def test_formato_invalido(caso, categoria) -> None:
    with pytest.raises(
        FormatoCategoriaInvalidoError,
        match="^La categoría solo admite letras mayúsculas, números y guion bajo$",
    ):
        caso.ejecutar(categoria)


@pytest.mark.parametrize("categoria", ["XYZ", "AVENTURA_2", "123"])
def test_formato_valido_pero_inexistente(caso, categoria) -> None:
    with pytest.raises(
        CategoriaCatalogoInexistenteError,
        match="^La categoría indicada no existe en el catálogo de parámetros$",
    ):
        caso.ejecutar(categoria)


def test_categoria_inactiva_se_trata_como_inexistente(caso, valores) -> None:
    aventura = next(v for v in valores.listar("TIPO_TURISMO") if v.codigo == "AVENTURA")
    valores.actualizar_estado("TIPO_TURISMO", aventura.id, False)
    with pytest.raises(CategoriaCatalogoInexistenteError):
        caso.ejecutar("AVENTURA")


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("repositorio", "metodo"), [("restricciones", "obtener"), ("valores", "listar_activos")])
def test_falla_de_base_de_datos(restricciones, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"restricciones": restricciones, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(
        PersistenciaRestriccionesError,
        match="^No fue posible consultar las restricciones de la categoría$",
    ):
        ConsultarRestriccionesCategoriaUseCase(restricciones, valores).ejecutar("AVENTURA")


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion(valores) -> None:
    repo = InMemoryRestriccionesCategoriaRepository()
    CargarRestriccionesDemostracion(repo).ejecutar()
    CargarRestriccionesDemostracion(repo).ejecutar()  # idempotente
    caso = ConsultarRestriccionesCategoriaUseCase(repo, valores)

    aventura = caso.ejecutar("AVENTURA")
    assert (aventura.data.edad_minima, len(aventura.data.restricciones)) == (12, 2)
    assert caso.ejecutar("ECOTURISMO").success is False
