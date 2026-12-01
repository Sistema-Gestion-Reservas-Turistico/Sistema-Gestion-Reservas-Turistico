import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import (
    obtener_repositorio_destinos,
    obtener_repositorio_territorios,
)
from app.domain.entities.departamento import Departamento
from app.domain.entities.destino import Destino
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.entities.pais import Pais
from app.main import app
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/geo/destinos"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    for destino in (
        Destino(15, "Reserva Natural Demo", 63690, tipos_turismo=["AVENTURA", "ECOTURISMO"]),
        Destino(20, "Mirador Demo", 63690, tipos_turismo=["ECOTURISMO"]),
        Destino(16, "Inactivo", 63690, tipos_turismo=["AVENTURA"], activo=False),
    ):
        repo.crear_si_no_existe(destino)
    return repo


@pytest.fixture
def cliente(destinos):
    territorios = InMemoryTerritorioRepository()
    territorios.crear_pais_si_no_existe(Pais(1, "Colombia"))
    territorios.crear_departamento_si_no_existe(Departamento(63, 1, "Quindío"))
    territorios.crear_municipio_si_no_existe(MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_destinos] = proveer(destinos)
    app.dependency_overrides[obtener_repositorio_territorios] = proveer(territorios)
    # TIPO_TURISMO son los parámetros sembrados al arrancar.
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def listar(cliente: TestClient, rol: str = "Cliente", **parametros):
    return cliente.get(RUTA, params=parametros, headers=encabezados(rol))


# ── Caso 1 y Caso 3: filtro y estructura ────────────────────────────────


def test_caso1_filtro_por_tipo_de_turismo(cliente: TestClient) -> None:
    respuesta = listar(cliente, tipo_turismo="AVENTURA")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de destinos exitosa",
        "errorCode": None,
        "data": {
            "tipo_turismo": "AVENTURA",
            "total": 1,
            "destinos": [
                {
                    "id_destino": 15,
                    "nombre": "Reserva Natural Demo",
                    "municipio": "Salento",
                    "departamento": "Quindío",
                    "tipos_turismo": ["AVENTURA", "ECOTURISMO"],
                }
            ],
        },
    }


def test_caso1_solo_destinos_del_tipo_y_total_correcto(cliente: TestClient) -> None:
    data = listar(cliente, tipo_turismo="ECOTURISMO").json()["data"]
    assert all("ECOTURISMO" in d["tipos_turismo"] for d in data["destinos"])
    assert data["total"] == len(data["destinos"]) == 2


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = listar(cliente, tipo_turismo="AVENTURA").json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"tipo_turismo", "total", "destinos"}
    assert isinstance(data["tipo_turismo"], str) and isinstance(data["total"], int)
    for destino in data["destinos"]:
        assert set(destino) == {"id_destino", "nombre", "municipio", "departamento", "tipos_turismo"}
        assert isinstance(destino["id_destino"], int)
        for campo in ("nombre", "municipio", "departamento"):
            assert isinstance(destino[campo], str), campo
        assert isinstance(destino["tipos_turismo"], list)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_sin_filtro_devuelve_todos_los_activos(cliente: TestClient) -> None:
    data = listar(cliente).json()["data"]
    assert data["tipo_turismo"] is None
    assert [d["id_destino"] for d in data["destinos"]] == [20, 15]


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert listar(cliente, rol, tipo_turismo="AVENTURA").status_code == 200


# ── Caso 2: sin destinos para el tipo ───────────────────────────────────


def test_caso2_sin_destinos_para_el_tipo(cliente: TestClient) -> None:
    respuesta = listar(cliente, tipo_turismo="CULTURAL")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen destinos para el tipo de turismo indicado",
        "errorCode": "NO_RESULTS",
        "data": {"tipo_turismo": "CULTURAL", "total": 0, "destinos": []},
    }


def test_caso2_aventura_sin_destinos_activos(cliente: TestClient, destinos) -> None:
    destinos._destinos.pop(15)  # solo queda el 16 de AVENTURA, que está inactivo
    respuesta = listar(cliente, tipo_turismo="AVENTURA")
    assert (respuesta.status_code, respuesta.json()["success"], respuesta.json()["data"]["total"]) == (200, False, 0)


# ── Caso 4: tipo inexistente ────────────────────────────────────────────


def test_caso4_tipo_inexistente_responde_400(cliente: TestClient) -> None:
    respuesta = listar(cliente, tipo_turismo="SUBMARINO")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El tipo de turismo indicado no existe en el catálogo de parámetros",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryDestinoRepository):
        def listar_activos(self):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_destinos] = proveer(RepositorioCaido())
    respuesta = listar(cliente, tipo_turismo="AVENTURA")

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible consultar los destinos",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad y convivencia con el POST de NEW-01 ───────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA).status_code == 401
    assert cliente.get(RUTA, headers={"Authorization": "Bearer x"}).status_code == 401


def test_el_post_de_registro_sigue_en_la_misma_ruta(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA,
        headers=encabezados("Administrador"),
        json={"nombre": "Nuevo", "id_municipio": 63690, "tipos_turismo": []},
    )
    assert respuesta.json()["message"] == "Debe indicar al menos un tipo de turismo"


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    rutas = cliente.get("/openapi.json").json()["paths"][RUTA]
    assert {"get", "post"} <= set(rutas)
    operacion = rutas["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "503"}
    parametro = next(p for p in operacion["parameters"] if p["name"] == "tipo_turismo")
    assert parametro["required"] is False
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert ejemplos["con_resultados"]["value"]["data"]["destinos"][0]["nombre"] == "Reserva Natural Demo"
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El tipo de turismo indicado no existe en el catálogo de parámetros"
