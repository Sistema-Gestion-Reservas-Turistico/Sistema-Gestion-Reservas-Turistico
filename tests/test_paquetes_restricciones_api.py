import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_restricciones
from app.main import app
from app.repositories.adapters.in_memory_restricciones_categoria_repository import (
    InMemoryRestriccionesCategoriaRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.cargar_restricciones_demostracion import (
    CargarRestriccionesDemostracion,
)


def ruta(categoria) -> str:
    return f"/api/v1/paquetes/catalogo/categorias/{categoria}/restricciones"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondiciones: AVENTURA con rango y dos restricciones; ECOTURISMO sin nada."""
    restricciones = InMemoryRestriccionesCategoriaRepository()
    CargarRestriccionesDemostracion(restricciones).ejecutar()
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_restricciones] = proveer(restricciones)
    # TIPO_TURISMO son los parámetros sembrados al arrancar.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, categoria="AVENTURA", rol="Cliente"):
    return cliente.get(ruta(categoria), headers=encabezados(rol))


# ── Caso 1 y Caso 3: restricciones y estructura ─────────────────────────


def test_caso1_restricciones_de_una_categoria(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de restricciones exitosa",
        "errorCode": None,
        "data": {
            "categoria": "AVENTURA",
            "edad_minima": 12,
            "edad_maxima_sugerida": 65,
            "restricciones": [
                "No apto para personas con problemas cardíacos",
                "Se requiere buena condición física",
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"categoria", "edad_minima", "edad_maxima_sugerida", "restricciones"}
    assert isinstance(data["categoria"], str)
    assert isinstance(data["edad_minima"], int) and isinstance(data["edad_maxima_sugerida"], int)
    assert isinstance(data["restricciones"], list)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


# ── Caso 2: categoría sin restricciones ─────────────────────────────────


def test_caso2_categoria_sin_restricciones(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "ECOTURISMO")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "La categoría no tiene restricciones registradas",
        "errorCode": "NO_RESULTS",
        "data": {
            "categoria": "ECOTURISMO",
            "edad_minima": None,
            "edad_maxima_sugerida": None,
            "restricciones": [],
        },
    }


# ── Caso 4: formato inválido y 404 ──────────────────────────────────────


@pytest.mark.parametrize("categoria", ["aventura-extrema", "aventura", "AVENTURA%20X"])
def test_caso4_formato_invalido_responde_400(cliente: TestClient, categoria) -> None:
    respuesta = consultar(cliente, categoria)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "La categoría solo admite letras mayúsculas, números y guion bajo", "BAD_REQUEST"
    )


def test_categoria_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "XYZ")

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "La categoría indicada no existe en el catálogo de parámetros", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRestriccionesCategoriaRepository):
        def obtener(self, categoria):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_restricciones] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar las restricciones de la categoría", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad y convivencia con las otras rutas del catálogo ────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta("AVENTURA")).status_code == 401
    assert cliente.get(ruta("AVENTURA"), headers={"Authorization": "Bearer x"}).status_code == 401


def test_no_choca_con_las_rutas_por_id_de_paquete(cliente: TestClient) -> None:
    assert cliente.get("/api/v1/paquetes/catalogo/301/recomendaciones", headers=encabezados()).status_code == 200


def test_con_los_datos_sembrados_al_arrancar() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        assert test_client.get(ruta("AVENTURA"), headers=encabezados()).json()["data"]["edad_minima"] == 12


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{categoria}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert any(p["name"] == "categoria" and p["in"] == "path" for p in operacion["parameters"])
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert ejemplos["con_restricciones"]["value"]["data"]["edad_minima"] == 12
    sin = ejemplos["sin_restricciones"]["value"]["data"]
    assert (sin["edad_minima"], sin["edad_maxima_sugerida"]) == (None, None)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "La categoría solo admite letras mayúsculas, números y guion bajo"
