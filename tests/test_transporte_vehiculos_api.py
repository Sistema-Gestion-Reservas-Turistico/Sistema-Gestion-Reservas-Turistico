import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.main import app
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryVehiculoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/transporte/vehiculos"

CUERPO_VALIDO = {
    "placa": "ABC123",
    "marca": "Chevrolet",
    "modelo_anio": 2023,
    "capacidad": 35,
    "tipo_vehiculo": "BUS",
}


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    obtener_repositorio_vehiculos.cache_clear()  # sin la placa ABC123 de otro test
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    obtener_repositorio_vehiculos.cache_clear()


def registrar(cliente: TestClient, **cambios):
    return cliente.post(RUTA, headers=encabezados(), json={**CUERPO_VALIDO, **cambios})


# ── Caso 1 y Caso 3: registro exitoso y estructura ──────────────────────


def test_caso1_registro_exitoso_de_un_vehiculo(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    cuerpo = sin_timestamp(respuesta.json())
    id_vehiculo = cuerpo["data"].pop("id_vehiculo")
    assert isinstance(id_vehiculo, int)
    assert cuerpo == {
        "success": True,
        "message": "Vehículo registrado exitosamente",
        "errorCode": None,
        "data": {
            "placa": "ABC123",
            "marca": "Chevrolet",
            "modelo_anio": 2023,
            "capacidad": 35,
            "tipo_vehiculo": "BUS",
            "estado": "ACTIVO",
        },
    }
    assert obtener_repositorio_vehiculos().obtener_por_id(id_vehiculo).estado == "ACTIVO"


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_vehiculo": int,
        "placa": str,
        "marca": str,
        "modelo_anio": int,
        "capacidad": int,
        "tipo_vehiculo": str,
        "estado": str,
    }
    assert set(cuerpo["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(cuerpo["data"][campo], tipo), campo
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


def test_no_choca_con_los_vehiculos_de_las_rutas(cliente: TestClient) -> None:
    # Los vehículos 1 y 2 vienen de la carga inicial de rutas (HU-26).
    assert registrar(cliente).json()["data"]["id_vehiculo"] == 3
    assert registrar(cliente, placa="TUR123").status_code == 409


# ── Caso 2: placa ya registrada ─────────────────────────────────────────


def test_caso2_placa_ya_registrada_responde_409(cliente: TestClient) -> None:
    assert registrar(cliente).status_code == 201
    respuesta = registrar(cliente, placa="abc123", marca="Mercedes-Benz")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "La placa ya está registrada",
        "errorCode": "CONFLICT",
        "data": None,
    }


# ── Caso 4: capacidad inválida y demás 400 ──────────────────────────────


def test_caso4_capacidad_cero_responde_400(cliente: TestClient) -> None:
    respuesta = registrar(cliente, capacidad=0)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "La capacidad debe ser un número entero mayor a 0",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"placa": "AB-123"}, "La placa debe tener el formato AAA123 (tres letras y tres números)"),
        ({"placa": None}, "La placa es obligatoria"),
        ({"marca": ""}, "La marca es obligatoria"),
        ({"modelo_anio": None}, "El año del modelo es obligatorio"),
        ({"tipo_vehiculo": "AVION"}, "El tipo de vehículo indicado no es un valor activo de la categoría TIPO_VEHICULO"),
    ],
)
def test_datos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == mensaje
    assert respuesta.json()["errorCode"] == "BAD_REQUEST"
    assert respuesta.json()["data"] is None


def test_campos_omitidos_responden_400(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(), json={})
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "La placa es obligatoria"


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"capacidad": "treinta"}, "La capacidad debe ser un número entero mayor a 0"),
        ({"capacidad": 35.5}, "La capacidad debe ser un número entero mayor a 0"),
        ({"capacidad": True}, "La capacidad debe ser un número entero mayor a 0"),
        ({"modelo_anio": "2023"}, "El año del modelo debe ser un número entero"),
        ({"placa": 123456}, "La placa debe ser texto con el formato AAA123"),
        ({"tipo_vehiculo": ["BUS"]}, "El tipo de vehículo debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": mensaje,
        "errorCode": "VALIDATION_ERROR",
        "data": None,
    }


def test_cuerpo_que_no_es_json_responde_400(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA,
        headers={**encabezados(), "Content-Type": "application/json"},
        content="esto no es json",
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El cuerpo de la solicitud no es un JSON válido"


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryVehiculoRepository):
        def registrar(self, vehiculo):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_vehiculos] = RepositorioCaido
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible registrar el vehículo",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO_VALIDO).status_code == 401
    assert cliente.post(
        RUTA, headers={"Authorization": "Bearer invalido"}, json=CUERPO_VALIDO
    ).status_code == 401


@pytest.mark.parametrize("rol", ["Conductor", "Cliente"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(rol), json=CUERPO_VALIDO)
    assert respuesta.status_code == 403
    assert respuesta.json()["success"] is False
    assert respuesta.json()["errorCode"] == "FORBIDDEN"


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "409", "503"}
    ejemplo_201 = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert ejemplo_201["message"] == "Vehículo registrado exitosamente"
    assert ejemplo_201["data"]["placa"] == "ABC123"
    assert ejemplo_201["data"]["capacidad"] == 35
    ejemplo_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == "La capacidad debe ser un número entero mayor a 0"
    assert ejemplo_400["errorCode"] == "BAD_REQUEST"
    assert "requestBody" in operacion
