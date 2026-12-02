from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.pagos import obtener_costeo_total
from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.domain.entities.costeo_paquete import MontosEnPesos
from app.domain.entities.paquete_turistico import ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import ESTADO_PAGADA, Reserva
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.interfaces.pagos import CosteoTotalService
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.services.security.jwt_tokens import crear_token_jwt


CLIENTE = 1


class CosteoSimulado(CosteoTotalService):
    """API_INT_CosteoTotal simulada: el 301 tiene los costos del ejemplo; el 303 no tiene costos."""

    def desglose_reserva(self, reserva):
        if reserva.id_paquete != 301:
            raise PrecioNoDisponibleError()
        return MontosEnPesos(4500000, 12000000, 3000000, 19500000, 3705000, 23205000)


def ruta(id_reserva) -> str:
    return f"/api/v1/reservas/{id_reserva}/resumen-cobro"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = CLIENTE) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, 'Cliente')}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: la 9001 es del cliente y el paquete 301 tiene costos definidos."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    for id_paquete in (301, 303):
        paquetes.crear_si_no_existe(PaqueteTuristico(
            id_paquete, "Aventura en el Eje Cafetero", "d", 15, "AVENTURA", "MEDIO",
            date(2027, 2, 5), date(2027, 2, 8), 20, "", ESTADO_PUBLICADO,
        ))
    reservas = InMemoryReservaRepository()
    reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301, cantidad_personas=2))
    reservas.crear_si_no_existe(Reserva(9002, CLIENTE, 301, estado_reserva=ESTADO_PAGADA))
    reservas.crear_si_no_existe(Reserva(9004, CLIENTE, 303))
    reservas.crear_si_no_existe(Reserva(9100, 77, 301))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(paquetes)
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    app.dependency_overrides[obtener_costeo_total] = proveer(CosteoSimulado())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_reserva=9001, id_usuario=CLIENTE):
    return cliente.get(ruta(id_reserva), headers=encabezados(id_usuario))


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_resumen_de_una_reserva_pendiente_de_pago(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta del resumen de cobro exitosa",
        "errorCode": None,
        "data": {
            "id_reserva": 9001,
            "id_paquete": 301,
            "nombre_paquete": "Aventura en el Eje Cafetero",
            "estado_reserva": "PENDIENTE_PAGO",
            "desglose": {"costo_transporte": 4500000, "costo_alojamiento": 12000000, "costo_alimentacion": 3000000},
            "subtotal": 19500000,
            "impuestos": 3705000,
            "total": 23205000,
            "moneda": "COP",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_reserva", "id_paquete", "nombre_paquete", "estado_reserva", "desglose",
        "subtotal", "impuestos", "total", "moneda",
    }
    assert set(data["desglose"]) == {"costo_transporte", "costo_alojamiento", "costo_alimentacion"}
    for campo in ("id_reserva", "id_paquete", "subtotal", "impuestos", "total"):
        assert isinstance(data[campo], int), campo
    assert all(isinstance(v, int) for v in data["desglose"].values())
    for campo in ("nombre_paquete", "estado_reserva", "moneda"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_reserva_pagada_se_resume_con_su_estado(cliente: TestClient) -> None:
    data = consultar(cliente, 9002).json()["data"]
    assert (data["estado_reserva"], data["total"]) == ("PAGADA", 23205000)


# ── Caso 2: inexistente o ajena ─────────────────────────────────────────


@pytest.mark.parametrize("id_reserva", [9999, 9100])
def test_caso2_reserva_inexistente_o_ajena(cliente: TestClient, id_reserva) -> None:
    respuesta = consultar(cliente, id_reserva)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe una reserva del cliente con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4 ──────────────────────────────────────────────────────────────


def test_caso4_identificador_invalido(cliente: TestClient) -> None:
    respuesta = consultar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador de la reserva no es válido", "BAD_REQUEST")


def test_paquete_sin_costos_responde_409(cliente: TestClient) -> None:
    respuesta = consultar(cliente, 9004)
    assert (respuesta.status_code, respuesta.json()["message"]) == (409, "El paquete de la reserva no tiene costos definidos")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryReservaRepository):
        def obtener_por_id(self, id_reserva):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_reservas] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar el resumen de cobro", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(9001)).status_code == 401


# ── Con los datos de demostración: mismo total que cobra HU-58 ──────────


def test_demo_resumen_y_pago_de_la_9001() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        token = c.post(
            "/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}
        ).json()["data"]["token"]
        data = c.get(ruta(9001), headers={"Authorization": f"Bearer {token}"}).json()["data"]
    assert (data["subtotal"], data["impuestos"], data["total"]) == (19500000, 3705000, 23205000)


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_reserva}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "409", "503"}
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["subtotal"], exito["data"]["total"]) == (19500000, 23205000)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador de la reserva no es válido"
