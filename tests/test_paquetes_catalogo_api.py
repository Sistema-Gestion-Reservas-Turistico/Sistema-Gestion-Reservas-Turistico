import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/paquetes/catalogo"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    obtener_repositorio_paquetes.cache_clear()  # el arranque siembra 301-303
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    obtener_repositorio_paquetes.cache_clear()


def consultar(cliente: TestClient, categoria: str | None = None, rol: str = "Cliente"):
    parametros = {} if categoria is None else {"categoria": categoria}
    return cliente.get(RUTA, headers=encabezados(rol), params=parametros)


# ── Caso 1 y Caso 3: filtro por categoría y estructura ──────────────────


def test_caso1_filtro_por_categoria(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "AVENTURA")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del catálogo de paquetes exitosa",
        "errorCode": None,
        "data": {
            "categoria": "AVENTURA",
            "total": 1,
            "paquetes": [
                {
                    "id_paquete": 301,
                    "nombre": "Aventura en el Valle de Cocora",
                    "categoria": "AVENTURA",
                    "nivel_exigencia": "MEDIO",
                    "destino": "Reserva Natural Demo",
                    "duracion_dias": 4,
                    "fecha_inicio": "2027-04-09",
                    "precio": 2450000,
                }
            ],
        },
    }


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, "AVENTURA").json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    assert set(cuerpo["data"]) == {"categoria", "total", "paquetes"}
    assert isinstance(cuerpo["data"]["categoria"], str)
    assert isinstance(cuerpo["data"]["total"], int)
    assert cuerpo["data"]["total"] == len(cuerpo["data"]["paquetes"])
    tipos = {
        "id_paquete": int,
        "nombre": str,
        "categoria": str,
        "nivel_exigencia": str,
        "destino": str,
        "duracion_dias": int,
        "fecha_inicio": str,
        "precio": int,
    }
    for paquete in cuerpo["data"]["paquetes"]:
        assert set(paquete) == set(tipos)
        for campo, tipo in tipos.items():
            assert isinstance(paquete[campo], tipo), campo
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


def test_sin_categoria_devuelve_todos_los_publicados(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert cuerpo["success"] is True
    assert cuerpo["data"]["categoria"] is None
    assert [p["id_paquete"] for p in cuerpo["data"]["paquetes"]] == [301, 302]
    assert cuerpo["data"]["total"] == 2


def test_paquetes_en_borrador_nunca_aparecen(cliente: TestClient) -> None:
    # Un paquete recién estructurado (HU-46) queda en BORRADOR.
    creado = cliente.post(
        "/api/v1/paquetes/admin",
        headers=encabezados("Administrador"),
        json={
            "nombre": "Aventura en el Eje Cafetero",
            "id_destino": 15,
            "categoria": "AVENTURA",
            "nivel_exigencia": "MEDIO",
            "fecha_inicio": "2027-02-05",
            "fecha_fin": "2027-02-08",
            "cupo_maximo": 30,
        },
    )
    assert creado.status_code == 201
    assert creado.json()["data"]["id_paquete"] == 1

    ids = [p["id_paquete"] for p in consultar(cliente, "AVENTURA").json()["data"]["paquetes"]]
    assert ids == [301]  # ni el nuevo (1) ni el borrador de demostración (303)


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, "AVENTURA", rol).status_code == 200


# ── Caso 2: categoría sin paquetes publicados ───────────────────────────


def test_caso2_categoria_sin_paquetes_publicados(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "ECOTURISMO")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen paquetes publicados para la categoría indicada",
        "errorCode": "NO_RESULTS",
        "data": {"categoria": "ECOTURISMO", "total": 0, "paquetes": []},
    }


# ── Caso 4: categoría inexistente ───────────────────────────────────────


@pytest.mark.parametrize("categoria", ["SUBMARINO", "MEDIO"])
def test_caso4_categoria_inexistente_responde_400(cliente: TestClient, categoria) -> None:
    respuesta = consultar(cliente, categoria)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "La categoría indicada no existe en el catálogo de parámetros",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPaqueteTuristicoRepository):
        def listar(self):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_paquetes] = RepositorioCaido
    respuesta = consultar(cliente, "AVENTURA")

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible consultar el catálogo de paquetes",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad: 401 ──────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA, params={"categoria": "AVENTURA"}).status_code == 401
    assert cliente.get(
        RUTA, headers={"Authorization": "Bearer invalido"}
    ).status_code == 401


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "503"}
    parametro = next(p for p in operacion["parameters"] if p["name"] == "categoria")
    assert (parametro["in"], parametro["required"]) == ("query", False)
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    exito = ejemplos["con_resultados"]["value"]
    assert exito["message"] == "Consulta del catálogo de paquetes exitosa"
    assert exito["data"]["paquetes"][0]["nombre"] == "Aventura en el Eje Cafetero"
    vacio = ejemplos["sin_resultados"]["value"]
    assert (vacio["success"], vacio["errorCode"], vacio["data"]["total"]) == (False, "NO_RESULTS", 0)
    ejemplo_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == "La categoría indicada no existe en el catálogo de parámetros"
