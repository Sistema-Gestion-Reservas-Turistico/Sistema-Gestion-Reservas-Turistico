import pytest

from app.domain.entities.departamento import Departamento
from app.domain.entities.destino import Destino
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.entities.pais import Pais
from app.domain.exceptions.listado_destinos import (
    PersistenciaListadoDestinosError,
    TipoTurismoNoExisteError,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_destinos_geograficos import (
    CargarDestinosGeograficosUseCase,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.consultar_destinos_por_tipo import (
    ConsultarDestinosPorTipoUseCase,
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_TURISMO: AVENTURA, ECOTURISMO, CULTURAL y GASTRONOMICO activos."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def territorios() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_pais_si_no_existe(Pais(1, "Colombia"))
    repo.crear_departamento_si_no_existe(Departamento(63, 1, "Quindío"))
    repo.crear_departamento_si_no_existe(Departamento(17, 1, "Caldas"))
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63))
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(17653, 5.35, 5.45, -75.10, -74.95, "Salamina", 17))
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    for destino in (
        Destino(15, "Reserva Natural Demo", 63690, tipos_turismo=["AVENTURA", "ECOTURISMO"]),
        Destino(20, "Mirador Demo", 63690, tipos_turismo=["ECOTURISMO"]),
        Destino(23, "Cascada", 17653, tipos_turismo=["aventura"]),  # guardado en minúsculas
        Destino(16, "Inactivo de aventura", 63690, tipos_turismo=["AVENTURA"], activo=False),
        Destino(30, "Sin tipos", 63690),
    ):
        repo.crear_si_no_existe(destino)
    return repo


@pytest.fixture
def caso(destinos, territorios, valores) -> ConsultarDestinosPorTipoUseCase:
    return ConsultarDestinosPorTipoUseCase(destinos, territorios, valores)


def ids(respuesta) -> list[int]:
    return [d.id_destino for d in respuesta.data.destinos]


# ── Filtro por tipo de turismo ──────────────────────────────────────────


def test_filtra_por_tipo_y_ordena_por_nombre(caso) -> None:
    respuesta = caso.ejecutar("AVENTURA")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de destinos exitosa"
    assert (respuesta.data.tipo_turismo, respuesta.data.total) == ("AVENTURA", 2)
    assert ids(respuesta) == [23, 15]  # Cascada, Reserva Natural Demo
    reserva = respuesta.data.destinos[1]
    assert (reserva.nombre, reserva.municipio, reserva.departamento) == ("Reserva Natural Demo", "Salento", "Quindío")
    assert reserva.tipos_turismo == ["AVENTURA", "ECOTURISMO"]
    assert respuesta.data.destinos[0].departamento == "Caldas"


def test_normaliza_el_tipo_al_codigo_registrado(caso) -> None:
    respuesta = caso.ejecutar("  ecoturismo ")
    assert respuesta.data.tipo_turismo == "ECOTURISMO"
    assert ids(respuesta) == [20, 15]


def test_excluye_inactivos(caso) -> None:
    assert 16 not in ids(caso.ejecutar("AVENTURA"))


# ── Listado sin filtro ──────────────────────────────────────────────────


@pytest.mark.parametrize("tipo", [None, "", "   "])
def test_sin_filtro_devuelve_todos_los_activos(caso, tipo) -> None:
    respuesta = caso.ejecutar(tipo)

    assert respuesta.success is True
    assert respuesta.data.tipo_turismo is None
    assert ids(respuesta) == [23, 20, 15, 30]
    assert respuesta.data.total == 4


def test_sin_destinos_activos(territorios, valores) -> None:
    respuesta = ConsultarDestinosPorTipoUseCase(InMemoryDestinoRepository(), territorios, valores).ejecutar()
    assert (respuesta.success, respuesta.mensaje, respuesta.data.total) == (False, "No existen destinos activos", 0)


# ── Sin coincidencias ───────────────────────────────────────────────────


def test_tipo_valido_sin_destinos(caso) -> None:
    respuesta = caso.ejecutar("CULTURAL")

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen destinos para el tipo de turismo indicado"
    assert (respuesta.data.tipo_turismo, respuesta.data.total, respuesta.data.destinos) == ("CULTURAL", 0, [])


# ── Validación contra el catálogo de parámetros ─────────────────────────


@pytest.mark.parametrize("tipo", ["SUBMARINO", "AVENTURA EXTREMA", "123"])
def test_tipo_inexistente(caso, tipo) -> None:
    with pytest.raises(
        TipoTurismoNoExisteError,
        match="^El tipo de turismo indicado no existe en el catálogo de parámetros$",
    ):
        caso.ejecutar(tipo)


def test_tipo_inactivo_se_trata_como_inexistente(caso, valores) -> None:
    aventura = next(v for v in valores.listar("TIPO_TURISMO") if v.codigo == "AVENTURA")
    valores.actualizar_estado("TIPO_TURISMO", aventura.id, False)
    with pytest.raises(TipoTurismoNoExisteError):
        caso.ejecutar("AVENTURA")


# ── Datos inconsistentes y fallas ───────────────────────────────────────


def test_municipio_sin_jerarquia_no_tumba_el_listado(destinos, territorios, valores) -> None:
    destinos.crear_si_no_existe(Destino(40, "Huérfano", 99999, tipos_turismo=["AVENTURA"]))
    respuesta = ConsultarDestinosPorTipoUseCase(destinos, territorios, valores).ejecutar("AVENTURA")
    huerfano = next(d for d in respuesta.data.destinos if d.id_destino == 40)
    assert (huerfano.municipio, huerfano.departamento) == ("", "")


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [
        ("destinos", "listar_activos"),
        ("territorios", "obtener_jerarquia_municipio"),
        ("valores", "listar_activos"),
    ],
)
def test_falla_de_base_de_datos(destinos, territorios, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"destinos": destinos, "territorios": territorios, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaListadoDestinosError, match="^No fue posible consultar los destinos$"):
        ConsultarDestinosPorTipoUseCase(destinos, territorios, valores).ejecutar("AVENTURA")


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion(valores) -> None:
    destinos, territorios = InMemoryDestinoRepository(), InMemoryTerritorioRepository()
    CargarDestinosGeograficosUseCase(destinos, territorios).ejecutar()
    caso = ConsultarDestinosPorTipoUseCase(destinos, territorios, valores)

    assert ids(caso.ejecutar("AVENTURA")) == [15]
    assert caso.ejecutar("CULTURAL").success is False
    assert 16 not in ids(caso.ejecutar())  # el demo inactivo no aparece
