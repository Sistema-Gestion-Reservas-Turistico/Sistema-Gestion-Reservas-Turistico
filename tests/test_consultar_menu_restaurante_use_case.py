import pytest

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.exceptions.alimentacion_paquete import RestauranteNoEncontradoError
from app.domain.exceptions.menu_restaurante import (
    DatosMenuInvalidosError,
    EtiquetaDietaInexistenteError,
    PersistenciaMenuError,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.repositories.adapters.in_memory_tarifas_paquete_repository import (
    InMemoryPlanAlimentacionRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_alojamiento_alimentacion import (
    CargarParametrosAlojamientoAlimentacion,
)
from app.services.use_cases.cargar_planes_alimentacion_demostracion import (
    CargarPlanesAlimentacionDemostracion,
)
from app.services.use_cases.consultar_menu_restaurante import ConsultarMenuRestauranteUseCase


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """RESTRICCION_ALIMENTARIA con VEGETARIANA (HU-04)."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosAlojamientoAlimentacion(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def restaurantes() -> InMemoryRestauranteRepository:
    repo = InMemoryRestauranteRepository()
    repo.crear_si_no_existe(Restaurante(12, "Aliado", menu=(
        ItemMenu("Bowl vegano", "ALMUERZO", "PAUSADO", 1032, 21000, ("VEGETARIANA",)),
        ItemMenu("Ensalada de quinua", "ALMUERZO", "DISPONIBLE", 1031, 18000, ("vegetariana",)),
        ItemMenu("Bandeja paisa", "ALMUERZO", "DISPONIBLE", 1029, 32000.5, (), ("HUEVO",)),
        ItemMenu("Pan sin gluten", "DESAYUNO", "DISPONIBLE", 1030, 9000, ("SIN_GLUTEN",), ("NUECES",)),
        ItemMenu("Jugo agotado", "DESAYUNO", "AGOTADO", 1033, 5000, ("VEGETARIANA",)),
    )))
    repo.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
    repo.crear_si_no_existe(Restaurante(14, "Solo carnes", menu=(ItemMenu("Churrasco", "ALMUERZO", id_item=1401, precio=40000),)))
    return repo


@pytest.fixture
def caso(restaurantes, valores) -> ConsultarMenuRestauranteUseCase:
    return ConsultarMenuRestauranteUseCase(restaurantes, valores)


def ids(respuesta) -> list[int]:
    return [i.id_item for i in respuesta.data.items]


# ── Filtro por etiqueta ─────────────────────────────────────────────────


def test_filtra_por_etiqueta(caso) -> None:
    respuesta = caso.ejecutar("12", "VEGETARIANA")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de carta con etiquetas de dieta exitosa"
    assert (respuesta.data.id_restaurante, respuesta.data.etiqueta_filtro, respuesta.data.total_items) == (12, "VEGETARIANA", 1)
    item = respuesta.data.items[0]
    assert (item.id_item, item.nombre, item.precio, item.alergenos) == (1031, "Ensalada de quinua", 18000, [])
    assert [(e.codigo, e.nombre) for e in item.etiquetas_dieta] == [("vegetariana", "Vegetariana")]


def test_normaliza_la_etiqueta_al_codigo_registrado(caso) -> None:
    assert caso.ejecutar(12, " vegetariana ").data.etiqueta_filtro == "VEGETARIANA"


# ── Exclusión de ítems no disponibles ───────────────────────────────────


def test_sin_filtro_solo_disponibles_ordenados(caso) -> None:
    respuesta = caso.ejecutar(12)
    assert respuesta.data.etiqueta_filtro is None
    assert ids(respuesta) == [1029, 1030, 1031]  # sin el PAUSADO (1032) ni el AGOTADO (1033)


def test_alergenos_precio_decimal_y_etiqueta_fuera_del_catalogo(caso) -> None:
    items = {i.id_item: i for i in caso.ejecutar(12).data.items}
    assert (items[1029].precio, items[1029].alergenos) == (32000.5, ["HUEVO"])
    assert [(e.codigo, e.nombre) for e in items[1030].etiquetas_dieta] == [("SIN_GLUTEN", "Sin gluten")]


# ── Sin resultados ──────────────────────────────────────────────────────


def test_sin_items_con_la_etiqueta(caso) -> None:
    respuesta = caso.ejecutar(14, "VEGETARIANA")

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen platillos con la etiqueta indicada en el restaurante"
    assert (respuesta.data.total_items, respuesta.data.items) == (0, [])


def test_restaurante_sin_platillos_disponibles(caso, restaurantes) -> None:
    restaurantes.crear_si_no_existe(Restaurante(15, "Vacío"))
    respuesta = caso.ejecutar(15)
    assert (respuesta.success, respuesta.mensaje) == (False, "El restaurante no tiene platillos disponibles")


# ── Validaciones ────────────────────────────────────────────────────────


@pytest.mark.parametrize("etiqueta", ["CARNIVORA", "SIN_GLUTEN"])  # SIN_GLUTEN no está en parámetros
def test_etiqueta_inexistente(caso, etiqueta) -> None:
    with pytest.raises(
        EtiquetaDietaInexistenteError,
        match="^La etiqueta de dieta indicada no existe en el catálogo de parámetros$",
    ):
        caso.ejecutar(12, etiqueta)


def test_etiqueta_inactiva(caso, valores) -> None:
    vegetariana = next(v for v in valores.listar("RESTRICCION_ALIMENTARIA") if v.codigo == "VEGETARIANA")
    valores.actualizar_estado("RESTRICCION_ALIMENTARIA", vegetariana.id, False)
    with pytest.raises(EtiquetaDietaInexistenteError):
        caso.ejecutar(12, "VEGETARIANA")


@pytest.mark.parametrize(
    ("id_restaurante", "mensaje"),
    [
        (None, "Debe indicar el restaurante"),
        ("", "Debe indicar el restaurante"),
        ("abc", "El identificador del restaurante debe ser un entero positivo"),
        ("0", "El identificador del restaurante debe ser un entero positivo"),
    ],
)
def test_restaurante_invalido(caso, id_restaurante, mensaje) -> None:
    with pytest.raises(DatosMenuInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(id_restaurante)


@pytest.mark.parametrize("id_restaurante", [13, 999])
def test_restaurante_inactivo_o_inexistente(caso, id_restaurante) -> None:
    with pytest.raises(RestauranteNoEncontradoError):
        caso.ejecutar(id_restaurante)


@pytest.mark.parametrize(("repositorio", "metodo"), [("restaurantes", "obtener_por_id"), ("valores", "listar")])
def test_falla_de_base_de_datos(restaurantes, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"restaurantes": restaurantes, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaMenuError, match="^No fue posible consultar la carta del restaurante$"):
        ConsultarMenuRestauranteUseCase(restaurantes, valores).ejecutar(12)


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion(valores) -> None:
    restaurantes = InMemoryRestauranteRepository()
    CargarPlanesAlimentacionDemostracion(InMemoryPlanAlimentacionRepository(), restaurantes).ejecutar()
    caso = ConsultarMenuRestauranteUseCase(restaurantes, valores)

    assert ids(caso.ejecutar(12, "VEGETARIANA")) == [1031]  # el bowl está PAUSADO
    assert caso.ejecutar(14, "VEGETARIANA").success is False
