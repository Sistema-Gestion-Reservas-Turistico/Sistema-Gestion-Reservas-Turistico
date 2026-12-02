from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import (
    obtener_disponibilidad_menu,
    obtener_repositorio_restaurantes,
)
from app.api.dependencies.paquetes import (
    obtener_repositorio_paquetes,
    obtener_repositorio_planes_alimentacion,
)
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.interfaces.alimentacion import DisponibilidadMenuService
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.repositories.adapters.in_memory_tarifas_paquete_repository import (
    InMemoryPlanAlimentacionRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


PAQUETE_301 = PaqueteTuristico(
    id_paquete=301, nombre="Aventura", descripcion="", id_destino=15, categoria="AVENTURA",
    nivel_exigencia="MEDIO", fecha_inicio=date(2027, 2, 5), fecha_fin=date(2027, 2, 8),
    cupo_maximo=30, condiciones="",
)
CUERPO = {"id_restaurante": 12, "tipo_alimentacion": "DESAYUNO", "dias": 4}


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/admin/{id_paquete}/alimentacion"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class MenuFijo(DisponibilidadMenuService):
    """API_INT_ValidaMenu simulada."""

    def __init__(self, disponible: bool = True, falla: Exception | None = None) -> None:
        self.disponible, self.falla = disponible, falla

    def tiene_menu_disponible(self, id_restaurante, tipo_alimentacion):
        if self.falla:
            raise self.falla
        return self.disponible


@pytest.fixture
def planes() -> InMemoryPlanAlimentacionRepository:
    return InMemoryPlanAlimentacionRepository()


@pytest.fixture
def cliente(planes):
    """Precondición: 301 en BORRADOR (4 días) y restaurante 12 activo."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Publicado", estado="PUBLICADO"))
    restaurantes = InMemoryRestauranteRepository()
    restaurantes.crear_si_no_existe(Restaurante(12, "Restaurante Aliado Central", menu=(ItemMenu("Calentado", "DESAYUNO"),)))
    restaurantes.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(paquetes)
    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(restaurantes)
    app.dependency_overrides[obtener_repositorio_planes_alimentacion] = proveer(planes)
    app.dependency_overrides[obtener_disponibilidad_menu] = proveer(MenuFijo())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def asociar(cliente: TestClient, id_paquete=301, rol="Administrador", **cambios):
    cuerpo = {k: v for k, v in {**CUERPO, **cambios}.items() if v is not ...}
    return cliente.post(ruta(id_paquete), headers=encabezados(rol), json=cuerpo)


# ── Caso 1 y Caso 3: asociación exitosa y estructura ────────────────────


def test_caso1_asociacion_exitosa(cliente: TestClient) -> None:
    respuesta = asociar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Plan de alimentación asociado al paquete exitosamente",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "id_restaurante": 12,
            "nombre_restaurante": "Restaurante Aliado Central",
            "tipo_alimentacion": "DESAYUNO",
            "dias": 4,
            "estado_asignacion": "ASIGNADO",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = asociar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_paquete", "id_restaurante", "nombre_restaurante", "tipo_alimentacion", "dias", "estado_asignacion"}
    for campo in ("id_paquete", "id_restaurante", "dias"):
        assert isinstance(data[campo], int), campo
    for campo in ("nombre_restaurante", "tipo_alimentacion", "estado_asignacion"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_dias_por_defecto_y_reemplazo(cliente: TestClient, planes) -> None:
    asociar(cliente, dias=2)
    respuesta = asociar(cliente, dias=...)
    assert respuesta.json()["data"]["dias"] == 4
    assert planes.obtener(301).dias == 4


# ── Caso 2: restaurante sin menú disponible ─────────────────────────────


def test_caso2_restaurante_sin_menu_disponible(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_menu] = proveer(MenuFijo(disponible=False))
    respuesta = asociar(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El restaurante no tiene menú disponible para el tipo de alimentación solicitado", "CONFLICT"
    )


def test_paquete_publicado_responde_409(cliente: TestClient) -> None:
    respuesta = asociar(cliente, 302)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        409, "El paquete ya no está en BORRADOR y no admite cambios en la alimentación",
    )


# ── Caso 4: días superiores a la duración y demás 400 ───────────────────


def test_caso4_dias_superiores_a_la_duracion(cliente: TestClient) -> None:
    respuesta = asociar(cliente, dias=10)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Los días del plan de alimentación no pueden superar la duración del paquete", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"tipo_alimentacion": "CENA"}, "El tipo de alimentación indicado no es un valor activo de TIPO_ALIMENTACION"),
        ({"id_restaurante": ...}, "Debe indicar el restaurante y el tipo de alimentación"),
        ({"dias": 0}, "Los días del plan de alimentación deben ser un entero mayor a 0"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asociar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"dias": "cuatro"}, "Los días del plan de alimentación deben ser un entero mayor a 0"),
        ({"id_restaurante": "12"}, "El identificador del restaurante debe ser un entero positivo"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asociar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("id_paquete", "cambios", "mensaje"),
    [
        (9999, {}, "No existe un paquete con el identificador indicado"),
        (301, {"id_restaurante": 13}, "No existe un restaurante activo con el identificador indicado"),
        (301, {"id_restaurante": 999}, "No existe un restaurante activo con el identificador indicado"),
    ],
)
def test_no_encontrados_responden_404(cliente: TestClient, id_paquete, cambios, mensaje) -> None:
    respuesta = asociar(cliente, id_paquete, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (404, mensaje)


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPlanAlimentacionRepository):
        def guardar(self, plan):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_planes_alimentacion] = proveer(RepositorioCaido())
    respuesta = asociar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible incluir el plan de alimentación en el paquete", "SERVICE_UNAVAILABLE"
    )


def test_alimentacion_no_responde_503(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_menu] = proveer(MenuFijo(falla=TimeoutError()))
    assert asociar(cliente).status_code == 503


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(ruta(301), json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor", "Guía"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert asociar(cliente, rol=rol).status_code == 403


# ── Integración real: HU-49 hace que NEW-07 exija costo_alimentacion ────


def test_con_plan_new07_exige_costo_de_alimentacion() -> None:
    caches = (obtener_repositorio_paquetes, obtener_repositorio_planes_alimentacion, obtener_repositorio_restaurantes)
    app.dependency_overrides.clear()
    for cache in caches:
        cache.cache_clear()
    admin = encabezados()
    try:
        with TestClient(app) as c:
            nuevo = c.post("/api/v1/paquetes/admin", headers=admin, json={
                "nombre": "Con comidas", "id_destino": 15, "categoria": "AVENTURA", "nivel_exigencia": "BAJO",
                "fecha_inicio": "2027-09-01", "fecha_fin": "2027-09-03", "cupo_maximo": 5,
            }).json()["data"]["id_paquete"]
            asociado = c.post(ruta(nuevo), headers=admin, json={"id_restaurante": 12, "tipo_alimentacion": "DESAYUNO"})
            assert (asociado.status_code, asociado.json()["data"]["dias"]) == (201, 3)
            # Restaurante demo 14: desayunos agotados (Caso 2 con datos reales).
            assert c.post(ruta(nuevo), headers=admin, json={"id_restaurante": 14, "tipo_alimentacion": "DESAYUNO"}).status_code == 409
            assert obtener_repositorio_planes_alimentacion().tiene_plan(nuevo)
    finally:
        for cache in caches:
            cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_paquete}")]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert "API_INT_ValidaMenu" in operacion["description"]
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["nombre_restaurante"], exito["data"]["dias"]) == ("Restaurante Aliado Central", 4)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Los días del plan de alimentación no pueden superar la duración del paquete"
