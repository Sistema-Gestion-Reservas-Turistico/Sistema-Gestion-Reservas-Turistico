from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import (
    obtener_repositorio_asignaciones_alojamiento,
    obtener_repositorio_paquetes,
    obtener_repositorio_planes_alimentacion,
    obtener_repositorio_tarifas_paquete,
    obtener_repositorio_vinculos_transporte,
)
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.entities.alimentacion import PlanAlimentacion
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.main import app
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_tarifas_paquete_repository import (
    InMemoryPlanAlimentacionRepository,
    InMemoryTarifasPaqueteRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


INICIO, FIN = date(2027, 2, 5), date(2027, 2, 8)
PAQUETE_301 = PaqueteTuristico(
    id_paquete=301, nombre="Aventura", descripcion="", id_destino=15, categoria="AVENTURA",
    nivel_exigencia="MEDIO", fecha_inicio=INICIO, fecha_fin=FIN, cupo_maximo=30, condiciones="",
)
CUERPO = {"costo_transporte": 4500000, "costo_alojamiento": 12000000, "costo_alimentacion": 3000000, "moneda": "COP"}


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/admin/{id_paquete}/tarifas"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def repos():
    """Precondición del Caso 1: 301 en BORRADOR con transporte, alojamiento y plan."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Publicado", estado="PUBLICADO"))
    vinculos = InMemoryVinculoTransporteRepository()
    vinculos.crear(VinculoTransporte(0, 301, 44, 18, INICIO, FIN))
    asignaciones = InMemoryAsignacionAlojamientoRepository()
    asignaciones.crear(AsignacionAlojamiento(0, 301, 27, "DOBLE", 2, INICIO, FIN), 100)
    planes = InMemoryPlanAlimentacionRepository()
    planes.guardar(PlanAlimentacion(301, 12, "DESAYUNO", 4))
    return {
        obtener_repositorio_paquetes: paquetes,
        obtener_repositorio_vinculos_transporte: vinculos,
        obtener_repositorio_asignaciones_alojamiento: asignaciones,
        obtener_repositorio_planes_alimentacion: planes,
        obtener_repositorio_tarifas_paquete: InMemoryTarifasPaqueteRepository(),
    }


@pytest.fixture
def cliente(repos):
    app.dependency_overrides.clear()
    for dependencia, repo in repos.items():
        app.dependency_overrides[dependencia] = proveer(repo)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, id_paquete=301, rol="Administrador", **cambios):
    return cliente.put(ruta(id_paquete), headers=encabezados(rol), json={**CUERPO, **cambios})


# ── Caso 1 y Caso 3: tarifas completas y estructura ─────────────────────


def test_caso1_registro_de_tarifas_completas(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Tarifas del paquete registradas exitosamente",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "costo_transporte": 4500000,
            "costo_alojamiento": 12000000,
            "costo_alimentacion": 3000000,
            "moneda": "COP",
            "subtotal_parcial": 19500000,
            "estado_tarifas": "COMPLETAS",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_paquete", "costo_transporte", "costo_alojamiento", "costo_alimentacion",
        "moneda", "subtotal_parcial", "estado_tarifas",
    }
    for campo in ("id_paquete", "costo_transporte", "costo_alojamiento", "costo_alimentacion", "subtotal_parcial"):
        assert isinstance(data[campo], int), campo
    assert isinstance(data["moneda"], str) and isinstance(data["estado_tarifas"], str)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_registrar_de_nuevo_reemplaza(cliente: TestClient, repos) -> None:
    registrar(cliente)
    respuesta = registrar(cliente, costo_alojamiento=10000000)
    assert respuesta.json()["data"]["subtotal_parcial"] == 17500000
    assert repos[obtener_repositorio_tarifas_paquete].obtener(301).costo_alojamiento == 10000000


# ── Caso 2: paquete publicado ───────────────────────────────────────────


def test_caso2_paquete_ya_publicado(cliente: TestClient) -> None:
    respuesta = registrar(cliente, 302)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El paquete ya está publicado; no se pueden modificar sus tarifas", "CONFLICT"
    )


# ── Caso 4: costo inválido y demás 400 ──────────────────────────────────


def test_caso4_costo_negativo(cliente: TestClient) -> None:
    respuesta = registrar(cliente, costo_transporte=-100)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Los costos deben ser números mayores o iguales a 0", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"moneda": "USD"}, "La moneda debe ser COP"),
        ({"costo_alojamiento": None}, "Los costos de transporte y alojamiento son obligatorios"),
        ({"costo_alimentacion": None}, "El paquete tiene plan de alimentación; costo_alimentacion es obligatorio"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"costo_transporte": "mucho"}, "Los costos deben ser números mayores o iguales a 0"),
        ({"moneda": 170}, "La moneda debe ser COP"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


def test_componente_no_vinculado(cliente: TestClient, repos) -> None:
    repos[obtener_repositorio_paquetes].crear_si_no_existe(replace(PAQUETE_301, id_paquete=305, nombre="Vacío"))
    respuesta = registrar(cliente, 305, costo_alimentacion=None)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        400, "El paquete no tiene transporte vinculado; no se puede registrar costo_transporte",
    )


# ── 404 ─────────────────────────────────────────────────────────────────


def test_paquete_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = registrar(cliente, 9999)
    assert (respuesta.status_code, respuesta.json()["message"]) == (404, "No existe un paquete con el identificador indicado")


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryTarifasPaqueteRepository):
        def guardar(self, tarifas):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_tarifas_paquete] = proveer(RepositorioCaido())
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar las tarifas del paquete", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.put(ruta(301), json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert registrar(cliente, rol=rol).status_code == 403


# ── Flujo real: HU-25 + HU-48 + NEW-07 + HU-50 con el paquete demo 303 ──


def test_flujo_hasta_publicar_con_las_tarifas_de_new07() -> None:
    caches = (
        obtener_repositorio_paquetes, obtener_repositorio_vinculos_transporte,
        obtener_repositorio_asignaciones_alojamiento, obtener_repositorio_tarifas_paquete,
    )
    app.dependency_overrides.clear()
    for cache in caches:
        cache.cache_clear()
    admin = encabezados()
    try:
        with TestClient(app) as c:
            assert c.post("/api/v1/transporte/asignaciones", headers=admin,
                          json={"id_vehiculo": 1, "id_paquete": 303, "id_ruta": 44}).status_code == 201
            assert c.post("/api/v1/paquetes/admin/303/alojamiento", headers=admin, json={
                "id_alojamiento": 27, "tipo_habitacion": "DOBLE", "cantidad_habitaciones": 5,
                "fecha_ingreso": "2027-06-01", "fecha_salida": "2027-06-05",
            }).status_code == 201
            # El 303 tiene plan de alimentación (demostración de HU-49).
            assert c.put(ruta(303), headers=admin, json=CUERPO).status_code == 200

            publicado = c.post("/api/v1/paquetes/admin/303/publicar", headers=admin).json()["data"]
            assert publicado["desglose"] == {
                "costo_transporte": 4500000, "costo_alojamiento": 12000000, "costo_alimentacion": 3000000,
            }
            assert publicado["total"] == 23205000
            # Ya publicado, las tarifas no se pueden cambiar.
            assert c.put(ruta(303), headers=admin, json=CUERPO).status_code == 409
    finally:
        for cache in caches:
            cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_paquete}")]["put"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert cuerpo["$ref"].endswith("RegistrarTarifasRequest")
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert exito["data"]["subtotal_parcial"] == 19500000
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Los costos deben ser números mayores o iguales a 0"
