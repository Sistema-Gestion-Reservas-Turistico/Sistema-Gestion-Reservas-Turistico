import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.entities.reserva import Reserva
from app.main import app
from app.repositories.adapters.in_memory_reserva_repository import (
    InMemoryReservaRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


CLIENTE = 5
OTRO_CLIENTE = 6


def ruta(id_reserva) -> str:
    return f"/api/v1/reservas/{id_reserva}/metodo-pago"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = CLIENTE, rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def reservas() -> InMemoryReservaRepository:
    """Precondiciones: 9001 PENDIENTE_PAGO y 9002 PAGADA, del cliente 5."""
    repo = InMemoryReservaRepository()
    repo.crear_si_no_existe(Reserva(9001, CLIENTE, 301))
    repo.crear_si_no_existe(Reserva(9002, CLIENTE, 302, estado_reserva="PAGADA"))
    repo.crear_si_no_existe(Reserva(9003, CLIENTE, 301, estado_reserva="CANCELADA"))
    repo.crear_si_no_existe(Reserva(9004, OTRO_CLIENTE, 301))
    return repo


@pytest.fixture
def cliente(reservas):
    app.dependency_overrides.clear()
    # Los parámetros (METODO_PAGO con PSE) son los sembrados al arrancar.
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def seleccionar(cliente: TestClient, id_reserva=9001, metodo="PSE", **encabezado):
    return cliente.put(ruta(id_reserva), headers=encabezados(**encabezado), json={"metodo_pago": metodo})


# ── Caso 1 y Caso 3: selección de PSE y estructura ──────────────────────


def test_caso1_seleccion_de_pse(cliente: TestClient, reservas) -> None:
    respuesta = seleccionar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Método de pago seleccionado exitosamente",
        "errorCode": None,
        "data": {
            "id_reserva": 9001,
            "metodo_pago": "PSE",
            "nombre": "PSE",
            "estado_reserva": "PENDIENTE_PAGO",
        },
    }
    assert reservas.obtener_por_id(9001).metodo_pago == "PSE"


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = seleccionar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_reserva", "metodo_pago", "nombre", "estado_reserva"}
    assert isinstance(data["id_reserva"], int)
    for campo in ("metodo_pago", "nombre", "estado_reserva"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_cambiar_de_metodo(cliente: TestClient, reservas) -> None:
    seleccionar(cliente)
    respuesta = seleccionar(cliente, metodo="TARJETA_CREDITO")
    assert respuesta.json()["data"]["nombre"] == "Tarjeta de crédito"
    assert reservas.obtener_por_id(9001).metodo_pago == "TARJETA_CREDITO"


# ── Caso 2: reserva ya pagada o cancelada ───────────────────────────────


@pytest.mark.parametrize("id_reserva", [9002, 9003])
def test_caso2_reserva_pagada_o_cancelada_responde_409(cliente: TestClient, id_reserva) -> None:
    respuesta = seleccionar(cliente, id_reserva)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "La reserva ya no admite cambios en el método de pago", "CONFLICT"
    )


# ── Caso 4: método no disponible y demás 400 ────────────────────────────


def test_caso4_metodo_no_disponible_responde_400(cliente: TestClient) -> None:
    respuesta = seleccionar(cliente, metodo="CHEQUE")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El método de pago seleccionado no está disponible", "BAD_REQUEST"
    )


@pytest.mark.parametrize("cuerpo", [{}, {"metodo_pago": None}, {"metodo_pago": " "}])
def test_metodo_faltante_responde_400(cliente: TestClient, cuerpo) -> None:
    respuesta = cliente.put(ruta(9001), headers=encabezados(), json=cuerpo)
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "Debe indicar el método de pago"


def test_metodo_con_tipo_invalido_responde_400_en_espanol(cliente: TestClient) -> None:
    respuesta = seleccionar(cliente, metodo=5)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El método de pago debe ser un código de texto", "VALIDATION_ERROR"
    )


def test_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = seleccionar(cliente, "abc")
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El identificador de la reserva no es válido"


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_reserva", [9999, 9004])
def test_reserva_inexistente_o_ajena_responde_404(cliente: TestClient, id_reserva) -> None:
    respuesta = seleccionar(cliente, id_reserva)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe una reserva con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryReservaRepository):
        def obtener_por_id(self, id_reserva):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_reservas] = proveer(RepositorioCaido())
    respuesta = seleccionar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el método de pago", "SERVICE_UNAVAILABLE"
    )


def test_falla_al_guardar_responde_503(cliente: TestClient, reservas) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    reservas.actualizar_metodo_pago = caer

    respuesta = seleccionar(cliente)
    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible registrar el método de pago"


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.put(ruta(9001), json={"metodo_pago": "PSE"}).status_code == 401
    assert cliente.put(
        ruta(9001), headers={"Authorization": "Bearer x"}, json={"metodo_pago": "PSE"}
    ).status_code == 401


# ── Con los datos demo y el login real ──────────────────────────────────


def test_flujo_con_el_cliente_de_prueba() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_reservas.cache_clear()
    obtener_repositorio_usuarios.cache_clear()
    try:
        with TestClient(app) as test_client:
            token = test_client.post(
                "/api/v1/auth/login",
                json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"},
            ).json()["data"]["token"]
            h = {"Authorization": f"Bearer {token}"}

            assert test_client.put(ruta(9001), headers=h, json={"metodo_pago": "PSE"}).status_code == 200
            assert test_client.put(ruta(9002), headers=h, json={"metodo_pago": "PSE"}).status_code == 409
            assert test_client.put(ruta(9001), headers=h, json={"metodo_pago": "CHEQUE"}).status_code == 400

            admin = test_client.post(
                "/api/v1/auth/login",
                json={"correo": "admin.demo@correo.com", "password": "Viaje2026"},
            ).json()["data"]["token"]
            ajena = test_client.put(
                ruta(9001), headers={"Authorization": f"Bearer {admin}"}, json={"metodo_pago": "PSE"}
            )
            assert ajena.status_code == 404
    finally:
        obtener_repositorio_reservas.cache_clear()
        obtener_repositorio_usuarios.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_reserva}")]["put"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert cuerpo["$ref"].endswith("SeleccionarMetodoPagoRequest")
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["id_reserva"], exito["data"]["metodo_pago"]) == (9001, "PSE")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El método de pago seleccionado no está disponible"
