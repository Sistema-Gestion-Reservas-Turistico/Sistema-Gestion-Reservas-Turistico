import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.huespedes import obtener_repositorio_huespedes
from app.domain.entities.huesped import ESTADO_CUENTA_CERRADA, CargoHuesped, Huesped
from app.main import app
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.security.jwt_tokens import crear_token_jwt


GUIA = 5
MINIBAR = {"concepto": "Minibar", "monto": 35000}


def ruta(id_huesped) -> str:
    return f"/api/v1/alojamiento/huespedes/{id_huesped}/cargos"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Guía", id_usuario: int = GUIA) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def repositorio_de_prueba() -> InMemoryHuespedRepository:
    """7001 abierto con 50.000 en cargos, 7002 cerrado, 7003 de otro guía."""
    repo = InMemoryHuespedRepository()
    repo.crear_si_no_existe(
        Huesped(7001, "Laura", 301, GUIA),
        [CargoHuesped(4999, 7001, "Lavandería", 20000), CargoHuesped(5000, 7001, "Restaurante", 30000)],
    )
    repo.crear_si_no_existe(Huesped(7002, "Carlos", 301, GUIA, ESTADO_CUENTA_CERRADA))
    repo.crear_si_no_existe(Huesped(7003, "Otro", 302, id_guia=99))
    return repo


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(repositorio_de_prueba())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, id_huesped=7001, rol="Guía", id_usuario=GUIA, **cambios):
    return cliente.post(ruta(id_huesped), headers=encabezados(rol, id_usuario), json={**MINIBAR, **cambios})


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_registro_exitoso_de_un_cargo(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Cargo registrado exitosamente",
        "errorCode": None,
        "data": {
            "id_cargo": 5001,
            "id_huesped": 7001,
            "concepto": "Minibar",
            "monto": 35000,
            "total_cargos": 85000,
            "moneda": "COP",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_cargo", "id_huesped", "concepto", "monto", "total_cargos", "moneda"}
    for campo in ("id_cargo", "id_huesped", "monto", "total_cargos"):
        assert isinstance(data[campo], int) and not isinstance(data[campo], bool), campo
    for campo in ("concepto", "moneda"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_el_total_se_acumula_entre_solicitudes(cliente: TestClient) -> None:
    registrar(cliente)
    data = registrar(cliente, concepto="Room service", monto=15000.0).json()["data"]
    assert (data["id_cargo"], data["monto"], data["total_cargos"]) == (5002, 15000, 100000)


# ── Caso 2: estado de cuenta cerrado ────────────────────────────────────


def test_caso2_estado_de_cuenta_cerrado(cliente: TestClient) -> None:
    respuesta = registrar(cliente, 7002)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error("El estado de cuenta del huésped está cerrado", "CONFLICT")


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_monto_cero(cliente: TestClient) -> None:
    respuesta = registrar(cliente, monto=0)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El monto debe ser un número mayor a 0", "BAD_REQUEST")


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ({"concepto": "Minibar", "monto": -100}, "El monto debe ser un número mayor a 0"),
        ({"concepto": "Minibar"}, "El monto debe ser un número mayor a 0"),
        ({"monto": 35000}, "Debe indicar el concepto del cargo"),
        ({"concepto": "  ", "monto": 35000}, "Debe indicar el concepto del cargo"),
        ({"concepto": "Minibar", "monto": 35000.5}, "El monto debe ser un valor entero en pesos colombianos (COP)"),
    ],
)
def test_datos_invalidos(cliente: TestClient, cuerpo, mensaje) -> None:
    respuesta = cliente.post(ruta(7001), headers=encabezados(), json=cuerpo)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ({"concepto": "Minibar", "monto": "35000"}, "El monto debe ser un número mayor a 0"),
        ({"concepto": "Minibar", "monto": True}, "El monto debe ser un número mayor a 0"),
        ({"concepto": 123, "monto": 35000}, "El concepto del cargo debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cuerpo, mensaje) -> None:
    respuesta = cliente.post(ruta(7001), headers=encabezados(), json=cuerpo)
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")
    assert respuesta.status_code == 400


def test_id_de_huesped_invalido(cliente: TestClient) -> None:
    respuesta = registrar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador del huésped no es válido")


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_huesped", [9999, 7003])
def test_huesped_inexistente_o_de_otro_guia_responde_404(cliente: TestClient, id_huesped) -> None:
    respuesta = registrar(cliente, id_huesped)
    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un huésped de sus tours con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryHuespedRepository):
        def registrar_cargo(self, cargo):
            raise ConnectionError("BD no disponible")

    repo = RepositorioCaido()
    repo.crear_si_no_existe(Huesped(7001, "Laura", 301, GUIA))
    app.dependency_overrides[obtener_repositorio_huespedes] = proveer(repo)
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el cargo del huésped", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(ruta(7001), json=MINIBAR).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor"])
def test_rol_distinto_de_guia_responde_403(cliente: TestClient, rol) -> None:
    respuesta = registrar(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["message"] == "Solo un usuario con rol Guía puede registrar cargos del huésped"


# ── Datos de demostración con el guía demo ──────────────────────────────


def test_demo_con_el_guia_de_prueba() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_huespedes.cache_clear()
    try:
        with TestClient(app) as c:
            token = c.post(
                "/api/v1/auth/login", json={"correo": "guia.demo@correo.com", "password": "Viaje2026"}
            ).json()["data"]["token"]
            h = {"Authorization": f"Bearer {token}"}
            exito = c.post(ruta(7001), headers=h, json=MINIBAR)
            assert exito.status_code == 201
            assert (exito.json()["data"]["id_cargo"], exito.json()["data"]["total_cargos"]) == (5001, 85000)
            cerrado = c.post(ruta(7002), headers=h, json=MINIBAR)
            assert cerrado.status_code == 409
    finally:
        obtener_repositorio_huespedes.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_huesped}")]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert cuerpo["$ref"].endswith("RegistrarCargoRequest")
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["monto"], exito["data"]["total_cargos"]) == (35000, 85000)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El monto debe ser un número mayor a 0"
    error_409 = operacion["responses"]["409"]["content"]["application/json"]["example"]
    assert (error_409["message"], error_409["data"]) == ("El estado de cuenta del huésped está cerrado", None)
