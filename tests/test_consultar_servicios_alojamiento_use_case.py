import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
)
from app.domain.exceptions.servicios_alojamiento import (
    PersistenciaServiciosAlojamientoError,
)
from app.domain.models.servicios_alojamiento import (
    SERVICIO_ALOJAMIENTO,
    icono_de_servicio,
    nombre_legible,
)
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_alojamientos_demostracion import (
    CargarAlojamientosDemostracion,
)
from app.services.use_cases.cargar_parametros_servicios_alojamiento import (
    CargarParametrosServiciosAlojamiento,
)
from app.services.use_cases.consultar_servicios_alojamiento import (
    ConsultarServiciosAlojamientoUseCase,
)


HABITACIONES = (HabitacionAlojamiento("DOBLE", 10, 2, 150000.0),)


def hotel(id_alojamiento, servicios=(), estado="ACTIVO", nombre=None) -> Alojamiento:
    return Alojamiento(
        id_alojamiento, nombre or f"Hotel {id_alojamiento}", "Calle 1", 63001,
        HABITACIONES, servicios=servicios, estado=estado,
    )


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosServiciosAlojamiento(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    repo = InMemoryAlojamientoRepository()
    repo.crear_si_no_existe(hotel(27, ("WIFI", "PISCINA", "DESAYUNO")))
    repo.crear_si_no_existe(hotel(28))
    repo.crear_si_no_existe(hotel(29, ("WIFI",), estado="INACTIVO"))
    repo.crear_si_no_existe(hotel(30, ("JACUZZI", "WIFI", "agua_caliente")))
    return repo


@pytest.fixture
def caso(alojamientos, valores) -> ConsultarServiciosAlojamientoUseCase:
    return ConsultarServiciosAlojamientoUseCase(alojamientos, valores)


# ── Servicios con ícono y orden alfabético ──────────────────────────────


def test_servicios_ordenados_por_nombre_con_icono(caso) -> None:
    respuesta = caso.ejecutar("27")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de servicios exitosa"
    assert (respuesta.data.id_alojamiento, respuesta.data.total) == (27, 3)
    assert [(s.codigo, s.nombre, s.icono) for s in respuesta.data.servicios] == [
        ("DESAYUNO", "Desayuno incluido", "cafe"),
        ("PISCINA", "Piscina", "piscina"),
        ("WIFI", "Wi-Fi gratuito", "wifi"),
    ]


def test_icono_generico_y_nombre_de_respaldo(caso) -> None:
    servicios = caso.ejecutar(30).data.servicios
    assert [(s.codigo, s.nombre, s.icono) for s in servicios] == [
        ("agua_caliente", "Agua caliente", "check"),
        ("JACUZZI", "Jacuzzi", "check"),
        ("WIFI", "Wi-Fi gratuito", "wifi"),
    ]


def test_el_nombre_sale_de_parametros(caso, valores) -> None:
    wifi = next(v for v in valores.listar(SERVICIO_ALOJAMIENTO) if v.codigo == "WIFI")
    valores.actualizar(SERVICIO_ALOJAMIENTO, wifi.id, "Internet de alta velocidad", None, None)
    nombres = [s.nombre for s in caso.ejecutar(27).data.servicios]
    assert "Internet de alta velocidad" in nombres


@pytest.mark.parametrize(
    ("codigo", "icono"),
    [("WIFI", "wifi"), ("wifi", "wifi"), ("DESAYUNO", "cafe"), ("SAUNA", "check")],
)
def test_icono_por_codigo(codigo, icono) -> None:
    assert icono_de_servicio(codigo) == icono


def test_nombre_legible() -> None:
    assert nombre_legible("AIRE_ACONDICIONADO") == "Aire acondicionado"


# ── Sin servicios ───────────────────────────────────────────────────────


def test_alojamiento_sin_servicios(caso, valores) -> None:
    def caer(*_):
        raise AssertionError("no debería consultar parámetros")
    valores.listar = caer

    respuesta = caso.ejecutar(28)
    assert respuesta.success is False
    assert respuesta.mensaje == "El alojamiento no tiene servicios registrados"
    assert (respuesta.data.id_alojamiento, respuesta.data.total, respuesta.data.servicios) == (28, 0, [])


# ── 400 / 404 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_alojamiento", ["abc", "0", "-1", True])
def test_identificador_invalido(caso, id_alojamiento) -> None:
    with pytest.raises(IdentificadorAlojamientoInvalidoError, match="^El identificador del alojamiento no es válido$"):
        caso.ejecutar(id_alojamiento)


@pytest.mark.parametrize("id_alojamiento", [9999, 29])
def test_alojamiento_inexistente_o_inactivo(caso, id_alojamiento) -> None:
    with pytest.raises(AlojamientoActivoNoEncontradoError):
        caso.ejecutar(id_alojamiento)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("repositorio", "metodo"), [("alojamientos", "obtener_por_id"), ("valores", "listar")])
def test_falla_de_base_de_datos(alojamientos, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"alojamientos": alojamientos, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(
        PersistenciaServiciosAlojamientoError,
        match="^No fue posible consultar los servicios del alojamiento$",
    ):
        ConsultarServiciosAlojamientoUseCase(alojamientos, valores).ejecutar(27)


# ── Datos de demostración y numeración de NEW-02 ────────────────────────


def test_alojamientos_de_demostracion(valores) -> None:
    repo = InMemoryAlojamientoRepository()
    CargarAlojamientosDemostracion(repo).ejecutar()
    CargarAlojamientosDemostracion(repo).ejecutar()  # idempotente
    caso = ConsultarServiciosAlojamientoUseCase(repo, valores)

    assert caso.ejecutar(27).data.total == 3
    assert caso.ejecutar(28).success is False


def test_new02_sigue_numerando_desde_1_y_salta_los_demo() -> None:
    repo = InMemoryAlojamientoRepository()
    CargarAlojamientosDemostracion(repo).ejecutar()
    ids = [repo.crear(hotel(0, nombre=f"Nuevo {i}")).id_alojamiento for i in range(30)]
    assert ids[:3] == [1, 2, 3]
    assert 27 not in ids and 28 not in ids
    assert ids[26:28] == [29, 30]
