from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import obtener_caso_consultar_avisos_destino
from app.domain.entities.destino import AvisoDestino, Destino
from app.main import app
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.consultar_avisos_destino import (
    ConsultarAvisosDestinoUseCase,
)


HOY = date(2026, 11, 29)
AVISO_VIGENTE = AvisoDestino(
    7, "RESTRICCION", "Acceso limitado a 50 personas por día en el sendero principal.",
    date(2026, 10, 1), date(2026, 12, 31),
)
AVISO_VENCIDO = AvisoDestino(6, "ALERTA", "Mirador cerrado", date(2026, 1, 15), date(2026, 3, 31))
AVISO_FUTURO = AvisoDestino(8, "ALERTA", "Temporada de lluvias", date(2027, 4, 1), date(2027, 5, 31))


def ruta(id_destino) -> str:
    return f"/api/v1/geo/destinos/{id_destino}/avisos"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(15, "Reserva Natural Demo", 63690, estado_destino="RESTRINGIDO",
                                    avisos=(AVISO_VENCIDO, AVISO_VIGENTE, AVISO_FUTURO)))
    repo.crear_si_no_existe(Destino(17, "Sin avisos vigentes", 63690, avisos=(AVISO_VENCIDO,)))
    repo.crear_si_no_existe(Destino(16, "Inactivo", 63690, activo=False))
    return repo


@pytest.fixture
def cliente(destinos):
    app.dependency_overrides.clear()
    # Fecha fija para que las pruebas no dependan del día en que se ejecutan.
    app.dependency_overrides[obtener_caso_consultar_avisos_destino] = (
        lambda: ConsultarAvisosDestinoUseCase(destinos, hoy=lambda: HOY)
    )
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_destino=15, rol="Cliente"):
    return cliente.get(ruta(id_destino), headers=encabezados(rol))


# ── Caso 1 y Caso 3: avisos vigentes y estructura ───────────────────────


def test_caso1_destino_con_avisos_vigentes(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de avisos del destino exitosa",
        "errorCode": None,
        "data": {
            "id_destino": 15,
            "estado_destino": "RESTRINGIDO",
            "total_avisos": 1,
            "avisos": [
                {
                    "id_aviso": 7,
                    "tipo": "RESTRICCION",
                    "mensaje": "Acceso limitado a 50 personas por día en el sendero principal.",
                    "vigente_desde": "2026-10-01",
                    "vigente_hasta": "2026-12-31",
                }
            ],
        },
    }


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    assert set(cuerpo["data"]) == {"id_destino", "estado_destino", "total_avisos", "avisos"}
    assert isinstance(cuerpo["data"]["id_destino"], int)
    assert cuerpo["data"]["estado_destino"] in {"ABIERTO", "RESTRINGIDO", "CERRADO"}
    assert cuerpo["data"]["total_avisos"] == len(cuerpo["data"]["avisos"])
    for aviso in cuerpo["data"]["avisos"]:
        assert set(aviso) == {"id_aviso", "tipo", "mensaje", "vigente_desde", "vigente_hasta"}
        assert isinstance(aviso["id_aviso"], int)
        for campo in ("tipo", "mensaje", "vigente_desde", "vigente_hasta"):
            assert isinstance(aviso[campo], str), campo
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol=rol).status_code == 200


# ── Caso 2: sin avisos vigentes ─────────────────────────────────────────


def test_caso2_destino_sin_avisos_vigentes(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 17)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El destino no tiene avisos vigentes",
        "errorCode": "NO_RESULTS",
        "data": {"id_destino": 17, "estado_destino": "ABIERTO", "total_avisos": 0, "avisos": []},
    }


# ── Caso 4: identificador inválido y 404 ────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El identificador del destino no es válido",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo_responde_404(cliente: TestClient, id_destino) -> None:
    respuesta = consultar(cliente, id_destino)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existe un destino activo con el identificador indicado",
        "errorCode": "NOT_FOUND",
        "data": None,
    }


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryDestinoRepository):
        def obtener_por_id(self, id_destino):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_caso_consultar_avisos_destino] = (
        lambda: ConsultarAvisosDestinoUseCase(RepositorioCaido(), hoy=lambda: HOY)
    )
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible consultar los avisos del destino",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad: 401 ──────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(15)).status_code == 401
    assert cliente.get(ruta(15), headers={"Authorization": "Bearer x"}).status_code == 401


# ── La ficha del destino (HU-16) sigue igual ────────────────────────────


def test_la_ficha_del_destino_no_cambia() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as cliente:
        ficha = cliente.get("/api/v1/geo/destinos/15", headers=encabezados()).json()
    assert ficha["success"] is True
    assert "estado_destino" not in ficha["data"] and "avisos" not in ficha["data"]


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    esquema = cliente.get("/openapi.json").json()
    operacion = esquema["paths"][ruta("{id_destino}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    data = esquema["components"]["schemas"]["AvisosDestinoDataSchema"]
    assert data["properties"]["estado_destino"]["enum"] == ["ABIERTO", "RESTRINGIDO", "CERRADO"]
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    exito = ejemplos["con_avisos"]["value"]
    assert (exito["data"]["estado_destino"], exito["data"]["avisos"][0]["id_aviso"]) == ("RESTRINGIDO", 7)
    vacio = ejemplos["sin_avisos"]["value"]
    assert (vacio["success"], vacio["message"], vacio["errorCode"]) == (
        False, "El destino no tiene avisos vigentes", "NO_RESULTS",
    )
    ejemplo_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == "El identificador del destino no es válido"
