from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.alimentacion import ItemMenu, PlanAlimentacion, Restaurante
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.exceptions.alimentacion_paquete import (
    DatosAlimentacionInvalidosError,
    MenuNoDisponibleError,
    PaqueteNoEditableAlimentacionError,
    PersistenciaAlimentacionError,
    RestauranteNoEncontradoError,
)
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.interfaces.alimentacion import DisponibilidadMenuService
from app.domain.models.alimentacion_paquete import AsociarAlimentacionCreate
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_restaurante_repository import (
    DisponibilidadMenuInterna,
    InMemoryRestauranteRepository,
)
from app.repositories.adapters.in_memory_tarifas_paquete_repository import (
    InMemoryPlanAlimentacionRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.asociar_alimentacion_paquete import AsociarAlimentacionPaqueteUseCase
from app.services.use_cases.cargar_parametros_alojamiento_alimentacion import (
    CargarParametrosAlojamientoAlimentacion,
)
from app.services.use_cases.cargar_planes_alimentacion_demostracion import (
    CargarPlanesAlimentacionDemostracion,
)


PAQUETE = PaqueteTuristico(
    id_paquete=301, nombre="Aventura", descripcion="", id_destino=15, categoria="AVENTURA",
    nivel_exigencia="MEDIO", fecha_inicio=date(2027, 2, 5), fecha_fin=date(2027, 2, 8),
    cupo_maximo=30, condiciones="",
)
DESAYUNO_4_DIAS = AsociarAlimentacionCreate(id_restaurante=12, tipo_alimentacion="DESAYUNO", dias=4)


class MenuFijo(DisponibilidadMenuService):
    """API_INT_ValidaMenu simulada que registra las consultas."""

    def __init__(self, disponible: bool = True, falla: Exception | None = None) -> None:
        self.disponible, self.falla = disponible, falla
        self.consultas = []

    def tiene_menu_disponible(self, id_restaurante, tipo_alimentacion):
        self.consultas.append((id_restaurante, tipo_alimentacion))
        if self.falla:
            raise self.falla
        return self.disponible


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    repo = InMemoryPaqueteTuristicoRepository()
    repo.crear_si_no_existe(PAQUETE)  # 4 días
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Publicado", estado="PUBLICADO"))
    return repo


@pytest.fixture
def restaurantes() -> InMemoryRestauranteRepository:
    repo = InMemoryRestauranteRepository()
    repo.crear_si_no_existe(Restaurante(12, "Restaurante Aliado Central", menu=(ItemMenu("Calentado", "DESAYUNO"),)))
    repo.crear_si_no_existe(Restaurante(13, "Cerrado", menu=(ItemMenu("Calentado", "DESAYUNO"),), estado="INACTIVO"))
    repo.crear_si_no_existe(Restaurante(14, "Sin desayunos", menu=(ItemMenu("Continental", "DESAYUNO", "AGOTADO"),)))
    return repo


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_ALIMENTACION con DESAYUNO (HU-04)."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosAlojamientoAlimentacion(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def planes() -> InMemoryPlanAlimentacionRepository:
    return InMemoryPlanAlimentacionRepository()


@pytest.fixture
def caso(paquetes, restaurantes, valores, planes) -> AsociarAlimentacionPaqueteUseCase:
    return AsociarAlimentacionPaqueteUseCase(
        paquetes, restaurantes, valores, DisponibilidadMenuInterna(restaurantes), planes
    )


# ── Asociación y reemplazo ──────────────────────────────────────────────


def test_asocia_el_plan(caso, planes) -> None:
    respuesta = caso.ejecutar("301", DESAYUNO_4_DIAS)

    assert respuesta.mensaje == "Plan de alimentación asociado al paquete exitosamente"
    d = respuesta.data
    assert (d.id_paquete, d.id_restaurante, d.nombre_restaurante) == (301, 12, "Restaurante Aliado Central")
    assert (d.tipo_alimentacion, d.dias, d.estado_asignacion) == ("DESAYUNO", 4, "ASIGNADO")
    assert planes.obtener(301) == PlanAlimentacion(301, 12, "DESAYUNO", 4)
    assert planes.tiene_plan(301) is True  # NEW-07 exigirá costo_alimentacion


def test_dias_por_defecto_es_la_duracion_del_paquete(caso) -> None:
    assert caso.ejecutar(301, replace(DESAYUNO_4_DIAS, dias=None)).data.dias == 4


@pytest.mark.parametrize("dias", [1, 3, 4])
def test_dias_dentro_de_la_duracion(caso, dias) -> None:
    assert caso.ejecutar(301, replace(DESAYUNO_4_DIAS, dias=dias)).data.dias == dias


def test_normaliza_el_tipo_al_codigo_registrado(caso) -> None:
    assert caso.ejecutar(301, replace(DESAYUNO_4_DIAS, tipo_alimentacion=" desayuno ")).data.tipo_alimentacion == "DESAYUNO"


def test_el_nuevo_plan_reemplaza_al_anterior(caso, planes, restaurantes) -> None:
    restaurantes.crear_si_no_existe(Restaurante(15, "Otro aliado", menu=(ItemMenu("Arepa", "DESAYUNO"),)))
    caso.ejecutar(301, DESAYUNO_4_DIAS)
    caso.ejecutar(301, AsociarAlimentacionCreate(15, "DESAYUNO", 2))
    assert planes.obtener(301) == PlanAlimentacion(301, 15, "DESAYUNO", 2)


# ── API_INT_ValidaMenu ──────────────────────────────────────────────────


def test_consulta_api_int_valida_menu(paquetes, restaurantes, valores, planes) -> None:
    menu = MenuFijo()
    AsociarAlimentacionPaqueteUseCase(paquetes, restaurantes, valores, menu, planes).ejecutar(301, DESAYUNO_4_DIAS)
    assert menu.consultas == [(12, "DESAYUNO")]


def test_restaurante_sin_menu_disponible(caso, planes) -> None:
    with pytest.raises(
        MenuNoDisponibleError,
        match="^El restaurante no tiene menú disponible para el tipo de alimentación solicitado$",
    ):
        caso.ejecutar(301, replace(DESAYUNO_4_DIAS, id_restaurante=14))
    assert planes.obtener(301) is None


def test_api_int_valida_menu_reporta_sin_menu(paquetes, restaurantes, valores, planes) -> None:
    caso = AsociarAlimentacionPaqueteUseCase(paquetes, restaurantes, valores, MenuFijo(disponible=False), planes)
    with pytest.raises(MenuNoDisponibleError):
        caso.ejecutar(301, DESAYUNO_4_DIAS)


def test_menu_interno_ignora_items_de_otro_tipo() -> None:
    restaurante = Restaurante(16, "Solo almuerzos", menu=(ItemMenu("Bandeja", "ALMUERZO"),))
    assert restaurante.tiene_disponible("DESAYUNO") is False
    assert restaurante.tiene_disponible("almuerzo") is True


# ── Estado del paquete, restaurante y tipo ──────────────────────────────


def test_paquete_publicado(caso) -> None:
    with pytest.raises(PaqueteNoEditableAlimentacionError):
        caso.ejecutar(302, DESAYUNO_4_DIAS)


def test_paquete_inexistente(caso) -> None:
    with pytest.raises(PaqueteNoEncontradoError):
        caso.ejecutar(9999, DESAYUNO_4_DIAS)


@pytest.mark.parametrize("id_restaurante", [13, 999])
def test_restaurante_inactivo_o_inexistente(caso, id_restaurante) -> None:
    with pytest.raises(RestauranteNoEncontradoError, match="^No existe un restaurante activo con el identificador indicado$"):
        caso.ejecutar(301, replace(DESAYUNO_4_DIAS, id_restaurante=id_restaurante))


def test_tipo_inexistente(caso) -> None:
    with pytest.raises(DatosAlimentacionInvalidosError, match="no es un valor activo de TIPO_ALIMENTACION"):
        caso.ejecutar(301, replace(DESAYUNO_4_DIAS, tipo_alimentacion="CENA"))


def test_tipo_inactivo(caso, valores) -> None:
    desayuno = next(v for v in valores.listar("TIPO_ALIMENTACION") if v.codigo == "DESAYUNO")
    valores.actualizar_estado("TIPO_ALIMENTACION", desayuno.id, False)
    with pytest.raises(DatosAlimentacionInvalidosError):
        caso.ejecutar(301, DESAYUNO_4_DIAS)


# ── Datos inválidos ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (replace(DESAYUNO_4_DIAS, dias=10), "Los días del plan de alimentación no pueden superar la duración del paquete"),
        (replace(DESAYUNO_4_DIAS, dias=5), "Los días del plan de alimentación no pueden superar la duración del paquete"),
        (replace(DESAYUNO_4_DIAS, dias=0), "Los días del plan de alimentación deben ser un entero mayor a 0"),
        (replace(DESAYUNO_4_DIAS, dias=True), "Los días del plan de alimentación deben ser un entero mayor a 0"),
        (replace(DESAYUNO_4_DIAS, id_restaurante=None), "Debe indicar el restaurante y el tipo de alimentación"),
        (replace(DESAYUNO_4_DIAS, tipo_alimentacion="  "), "Debe indicar el restaurante y el tipo de alimentación"),
        (replace(DESAYUNO_4_DIAS, id_restaurante=0), "El identificador del restaurante debe ser un entero positivo"),
    ],
)
def test_datos_invalidos(caso, datos, mensaje) -> None:
    with pytest.raises(DatosAlimentacionInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(301, datos)


@pytest.mark.parametrize("id_paquete", ["abc", "0"])
def test_identificador_invalido(caso, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError):
        caso.ejecutar(id_paquete, DESAYUNO_4_DIAS)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("paquetes", "obtener_por_id"), ("restaurantes", "obtener_por_id"), ("valores", "listar_activos"), ("planes", "guardar")],
)
def test_falla_de_base_de_datos(paquetes, restaurantes, valores, planes, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    objetivo = {"paquetes": paquetes, "restaurantes": restaurantes, "valores": valores, "planes": planes}[repositorio]
    setattr(objetivo, metodo, caer)
    caso = AsociarAlimentacionPaqueteUseCase(paquetes, restaurantes, valores, MenuFijo(), planes)

    with pytest.raises(PersistenciaAlimentacionError, match="^No fue posible incluir el plan de alimentación en el paquete$"):
        caso.ejecutar(301, DESAYUNO_4_DIAS)


def test_alimentacion_no_responde(paquetes, restaurantes, valores, planes) -> None:
    caso = AsociarAlimentacionPaqueteUseCase(paquetes, restaurantes, valores, MenuFijo(falla=TimeoutError()), planes)
    with pytest.raises(PersistenciaAlimentacionError):
        caso.ejecutar(301, DESAYUNO_4_DIAS)


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion() -> None:
    planes, restaurantes = InMemoryPlanAlimentacionRepository(), InMemoryRestauranteRepository()
    CargarPlanesAlimentacionDemostracion(planes, restaurantes).ejecutar()
    CargarPlanesAlimentacionDemostracion(planes, restaurantes).ejecutar()  # idempotente

    assert restaurantes.obtener_por_id(12).tiene_disponible("DESAYUNO")
    assert not restaurantes.obtener_por_id(14).tiene_disponible("DESAYUNO")
    assert not restaurantes.obtener_por_id(13).activo
    assert planes.obtener(303) == PlanAlimentacion(303, 12, "DESAYUNO", 5)
