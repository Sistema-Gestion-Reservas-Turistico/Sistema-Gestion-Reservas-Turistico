from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import obtener_repositorio_destinos
from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.domain.entities.destino import Destino
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.main import app
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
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
)


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/catalogo/{id_paquete}/distintivos"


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
    """301: AVENTURA con destino AVENTURA + ECOTURISMO. 303 publicado sin
    distintivos activos: categoría y destino con códigos fuera del catálogo."""
    destinos = InMemoryDestinoRepository()
    destinos.crear_si_no_existe(Destino(15, "Reserva", 63690, tipos_turismo=["AVENTURA", "ECOTURISMO"]))
    destinos.crear_si_no_existe(Destino(17, "Sin tipos", 63690))
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=303, nombre="Sin distintivos", id_destino=17, categoria="RETIRADA"))
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=304, nombre="Borrador", estado="BORRADOR"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(paquetes)
    app.dependency_overrides[obtener_repositorio_destinos] = proveer(destinos)
    # TIPO_TURISMO son los parámetros sembrados al arrancar.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_paquete=301, rol="Cliente"):
    return cliente.get(ruta(id_paquete), headers=encabezados(rol))


# ── Caso 1 y Caso 3: distintivos y estructura ───────────────────────────


def test_caso1_distintivos_de_un_paquete(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de distintivos exitosa",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "total": 2,
            "distintivos": [
                {"codigo": "AVENTURA", "nombre": "Aventura", "icono": "montana"},
                {"codigo": "ECOTURISMO", "nombre": "Ecoturismo", "icono": "hoja"},
            ],
        },
    }


def test_caso1_no_se_repiten(cliente: TestClient) -> None:
    codigos = [d["codigo"] for d in consultar(cliente).json()["data"]["distintivos"]]
    assert len(codigos) == len(set(codigos))


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_paquete", "total", "distintivos"}
    assert isinstance(data["id_paquete"], int) and isinstance(data["total"], int)
    for distintivo in data["distintivos"]:
        assert set(distintivo) == {"codigo", "nombre", "icono"}
        assert all(isinstance(v, str) for v in distintivo.values())
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


# ── Caso 2: paquete sin distintivos ─────────────────────────────────────


def test_caso2_paquete_sin_distintivos(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 303)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El paquete no tiene distintivos asignados",
        "errorCode": "NO_RESULTS",
        "data": {"id_paquete": 303, "total": 0, "distintivos": []},
    }


# ── Caso 4: identificador inválido y 404 ────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador del paquete no es válido", "BAD_REQUEST"
    )


@pytest.mark.parametrize("id_paquete", [9999, 304])
def test_inexistente_o_borrador_responde_404(cliente: TestClient, id_paquete) -> None:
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
        "No fue posible consultar los distintivos del paquete", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(301)).status_code == 401
    assert cliente.get(ruta(301), headers={"Authorization": "Bearer x"}).status_code == 401


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_paquete}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    assert any(p["name"] == "id_paquete" and p["in"] == "path" for p in operacion["parameters"])
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert [d["nombre"] for d in ejemplos["con_distintivos"]["value"]["data"]["distintivos"]] == [
        "Aventura", "Ecoturismo",
    ]
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador del paquete no es válido"
