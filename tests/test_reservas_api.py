from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.domain.entities.paquete_turistico import ESTADO_BORRADOR, ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import Reserva
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/reservas"
PASAJEROS = [
    {"documento": "1094123456", "nombre": "Laura Gómez", "fecha_nacimiento": "1990-05-14"},
    {"documento": "1094654321", "nombre": "Andrés Gómez", "fecha_nacimiento": "1988-11-02"},
]
CUERPO = {"id_paquete": 301, "num_viajeros": 2, "pasajeros": PASAJEROS}


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = 1) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, 'Cliente')}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def paquete(id_paquete: int, cupo: int, estado: str = ESTADO_PUBLICADO) -> PaqueteTuristico:
    return PaqueteTuristico(
        id_paquete, "Aventura en el Eje Cafetero", "d", 15, "AVENTURA", "MEDIO",
        date(2027, 2, 5), date(2027, 2, 8), cupo, "", estado,
    )


@pytest.fixture
def cliente():
    """Precondición: el paquete 301 está PUBLICADO con 20 cupos libres; el 302 tiene un solo cupo libre."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(paquete(301, 20))
    paquetes.crear_si_no_existe(paquete(302, 3))
    paquetes.crear_si_no_existe(paquete(303, 20, ESTADO_BORRADOR))
    reservas = InMemoryReservaRepository()
    reservas.crear_si_no_existe(Reserva(9000, 99, 302, cantidad_personas=2))  # deja 1 cupo en el 302
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(paquetes)
    app.dependency_overrides[obtener_repositorio_reservas] = proveer(reservas)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def reservar(cliente: TestClient, **cambios):
    return cliente.post(RUTA, headers=encabezados(), json={**CUERPO, **cambios})


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_reserva_exitosa(cliente: TestClient) -> None:
    respuesta = reservar(cliente)

    assert respuesta.status_code == 201
    cuerpo = sin_timestamp(respuesta.json())
    retenido = cuerpo["data"].pop("cupo_retenido_hasta")
    assert cuerpo == {
        "success": True,
        "message": "Reserva creada exitosamente. Cupo retenido mientras se completa el pago",
        "errorCode": None,
        "data": {
            "id_reserva": 9001,
            "id_paquete": 301,
            "nombre_paquete": "Aventura en el Eje Cafetero",
            "num_viajeros": 2,
            "fecha_inicio": "2027-02-05",
            "fecha_fin": "2027-02-08",
            "estado": "PENDIENTE_PAGO",
        },
    }
    assert retenido and retenido.endswith("-05:00")


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = reservar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_reserva", "id_paquete", "nombre_paquete", "num_viajeros",
        "fecha_inicio", "fecha_fin", "estado", "cupo_retenido_hasta",
    }
    for campo in ("id_reserva", "id_paquete", "num_viajeros"):
        assert isinstance(data[campo], int), campo
    for campo in ("nombre_paquete", "estado"):
        assert isinstance(data[campo], str), campo
    for campo in ("fecha_inicio", "fecha_fin"):
        assert date.fromisoformat(data[campo]).isoformat() == data[campo]
    assert datetime.fromisoformat(data["cupo_retenido_hasta"]).tzinfo is not None
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: cupos insuficientes ─────────────────────────────────────────


def test_caso2_cupos_insuficientes(cliente: TestClient) -> None:
    respuesta = reservar(cliente, id_paquete=302)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El paquete no tiene cupos suficientes para el número de viajeros", "CONFLICT"
    )


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_pasajeros_incompletos(cliente: TestClient) -> None:
    respuesta = reservar(cliente, pasajeros=PASAJEROS[:1])

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("Debe registrar los datos de cada pasajero", "BAD_REQUEST")


def test_menor_de_la_edad_minima(cliente: TestClient) -> None:
    respuesta = reservar(cliente, pasajeros=[PASAJEROS[0], {**PASAJEROS[1], "fecha_nacimiento": "2020-01-01"}])
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        400, "El pasajero 2 no cumple la edad mínima de 12 años para la categoría AVENTURA",
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"num_viajeros": "2"}, "El número de viajeros debe ser un entero mayor a 0"),
        ({"id_paquete": "301"}, "El identificador del paquete debe ser un entero positivo"),
        ({"pasajeros": "Laura"}, "Debe registrar los datos de cada pasajero"),
        ({"pasajeros": [{**PASAJEROS[0], "documento": 123}, PASAJEROS[1]]}, "El documento de cada pasajero debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = reservar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_paquete", [9999, 303])
def test_paquete_inexistente_o_no_publicado(cliente: TestClient, id_paquete) -> None:
    respuesta = reservar(cliente, id_paquete=id_paquete)
    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un paquete publicado con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryReservaRepository):
        def crear_con_cupo(self, reserva, cupo_maximo, ahora):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_reservas] = proveer(RepositorioCaido())
    respuesta = reservar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error("No fue posible crear la reserva", "SERVICE_UNAVAILABLE")


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO).status_code == 401


# ── Con los datos de demostración: la reserva nueva sirve para HU-57 ────


def test_demo_reserva_y_metodo_de_pago() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_reservas.cache_clear()
    try:
        with TestClient(app) as c:
            token = c.post(
                "/api/v1/auth/login", json={"correo": "cliente.activo@correo.com", "password": "Viaje2026"}
            ).json()["data"]["token"]
            h = {"Authorization": f"Bearer {token}"}
            creada = c.post(RUTA, headers=h, json=CUERPO)
            assert (creada.status_code, creada.json()["data"]["id_reserva"]) == (201, 9004)
            pago = c.put(f"{RUTA}/9004/metodo-pago", headers=h, json={"metodo_pago": "PSE"})
            assert pago.status_code == 200
    finally:
        obtener_repositorio_reservas.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "404", "409", "503"}
    assert operacion["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("CrearReservaRequest")
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["id_reserva"], exito["data"]["estado"]) == (9001, "PENDIENTE_PAGO")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Debe registrar los datos de cada pasajero"
