from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.domain.entities.paquete_turistico import PaqueteTuristico, Recomendacion
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


PAQUETE_301 = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 4, 9),
    fecha_fin=date(2027, 4, 12),
    cupo_maximo=20,
    condiciones="",
    estado="PUBLICADO",
    recomendaciones=(
        Recomendacion("ROPA", "Chaqueta impermeable"),
        Recomendacion("CALZADO", "Botas de senderismo"),
        Recomendacion("EQUIPO", "Linterna frontal"),
    ),
)


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/catalogo/{id_paquete}/recomendaciones"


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
    """Precondiciones: 301 publicado con 3 recomendaciones; 302 publicado sin ninguna."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Sin recos", recomendaciones=()))
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=303, nombre="Borrador", estado="BORRADOR"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(paquetes)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_paquete=301, rol="Cliente"):
    return cliente.get(ruta(id_paquete), headers=encabezados(rol))


# ── Caso 1 y Caso 3: recomendaciones y estructura ───────────────────────


def test_caso1_recomendaciones_de_un_paquete(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de recomendaciones exitosa",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "total": 3,
            "recomendaciones": [
                {"tipo": "ROPA", "descripcion": "Chaqueta impermeable"},
                {"tipo": "CALZADO", "descripcion": "Botas de senderismo"},
                {"tipo": "EQUIPO", "descripcion": "Linterna frontal"},
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_paquete", "total", "recomendaciones"}
    assert isinstance(data["id_paquete"], int) and isinstance(data["total"], int)
    for recomendacion in data["recomendaciones"]:
        assert set(recomendacion) == {"tipo", "descripcion"}
        assert recomendacion["tipo"] in {"ROPA", "CALZADO", "EQUIPO"}
        assert isinstance(recomendacion["descripcion"], str)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


# ── Caso 2: paquete sin recomendaciones ─────────────────────────────────


def test_caso2_paquete_sin_recomendaciones(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 302)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El paquete no tiene recomendaciones registradas",
        "errorCode": "NO_RESULTS",
        "data": {"id_paquete": 302, "total": 0, "recomendaciones": []},
    }


# ── Caso 4: identificador inválido y 404 ────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador del paquete no es válido", "BAD_REQUEST"
    )


@pytest.mark.parametrize("id_paquete", [9999, 303])
def test_inexistente_o_no_publicado_responde_404(cliente: TestClient, id_paquete) -> None:
    respuesta = consultar(cliente, id_paquete)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un paquete publicado con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPaqueteTuristicoRepository):
        def obtener_por_id(self, id_paquete):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar las recomendaciones del paquete", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(301)).status_code == 401
    assert cliente.get(ruta(301), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Registro en HU-46 y consulta en HU-53 ───────────────────────────────


CUERPO_HU46 = {
    "nombre": "Ruta con recomendaciones",
    "id_destino": 15,
    "categoria": "AVENTURA",
    "nivel_exigencia": "MEDIO",
    "fecha_inicio": "2027-09-01",
    "fecha_fin": "2027-09-03",
    "cupo_maximo": 10,
}


def test_hu46_guarda_las_recomendaciones(cliente: TestClient) -> None:
    respuesta = cliente.post(
        "/api/v1/paquetes/admin",
        headers=encabezados("Administrador"),
        json={**CUERPO_HU46, "recomendaciones": [
            {"tipo": "equipo", "descripcion": "Bastones"},
            {"tipo": "ROPA", "descripcion": "Gorra"},
        ]},
    )
    assert respuesta.status_code == 201
    assert "recomendaciones" not in respuesta.json()["data"]  # la respuesta de HU-46 no cambia

    repo = app.dependency_overrides[obtener_repositorio_paquetes]()
    guardado = repo.obtener_por_id(respuesta.json()["data"]["id_paquete"])
    assert guardado.recomendaciones == (Recomendacion("EQUIPO", "Bastones"), Recomendacion("ROPA", "Gorra"))
    # Mientras siga en BORRADOR no se muestra al cliente.
    assert consultar(cliente, guardado.id_paquete).status_code == 404


def test_hu46_sin_recomendaciones_sigue_funcionando(cliente: TestClient) -> None:
    respuesta = cliente.post("/api/v1/paquetes/admin", headers=encabezados("Administrador"), json=CUERPO_HU46)
    assert respuesta.status_code == 201


@pytest.mark.parametrize(
    ("recomendaciones", "mensaje"),
    [
        ([{"tipo": "COMIDA", "descripcion": "Snacks"}], "El tipo de recomendación debe ser ROPA, CALZADO o EQUIPO"),
        ([{"tipo": "ROPA"}], "Cada recomendación debe tener una descripción"),
        ("ropa", "Las recomendaciones deben ser una lista de objetos con tipo y descripcion"),
        ([{"tipo": 5, "descripcion": "x"}], "El tipo de recomendación debe ser texto"),
    ],
)
def test_hu46_rechaza_recomendaciones_invalidas(cliente: TestClient, recomendaciones, mensaje) -> None:
    respuesta = cliente.post(
        "/api/v1/paquetes/admin",
        headers=encabezados("Administrador"),
        json={**CUERPO_HU46, "recomendaciones": recomendaciones},
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == mensaje


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    esquema = cliente.get("/openapi.json").json()
    operacion = esquema["paths"][ruta("{id_paquete}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert any(p["name"] == "id_paquete" and p["in"] == "path" for p in operacion["parameters"])
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert [r["descripcion"] for r in ejemplos["con_recomendaciones"]["value"]["data"]["recomendaciones"]] == [
        "Chaqueta impermeable", "Botas de senderismo", "Linterna frontal",
    ]
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador del paquete no es válido"
    assert "recomendaciones" in esquema["components"]["schemas"]["EstructurarPaqueteRequest"]["properties"]
