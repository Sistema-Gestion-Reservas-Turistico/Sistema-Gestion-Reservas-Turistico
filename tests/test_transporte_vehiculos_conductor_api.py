from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.conductores import obtener_repositorio_asignaciones_conductor
from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.domain.entities.ruta_transporte import Vehiculo
from app.main import app
from app.repositories.adapters.in_memory_asignacion_conductor_repository import (
    InMemoryAsignacionConductorRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryVehiculoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


def ruta(id_vehiculo) -> str:
    return f"/api/v1/transporte/vehiculos/{id_vehiculo}/conductor"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Vehículos 18 y 20 ACTIVOS; conductores reales sembrados al arrancar."""
    vehiculos = InMemoryVehiculoRepository()
    vehiculos.crear_si_no_existe(Vehiculo(18, "ABC123", capacidad=35))
    vehiculos.crear_si_no_existe(Vehiculo(20, "XYZ789", capacidad=30))
    vehiculos.crear_si_no_existe(Vehiculo(21, "OFF001", capacidad=40, estado="INACTIVO"))
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        app.dependency_overrides[obtener_repositorio_vehiculos] = proveer(vehiculos)
        app.dependency_overrides[obtener_repositorio_asignaciones_conductor] = proveer(
            InMemoryAsignacionConductorRepository()
        )
        yield test_client
    app.dependency_overrides.clear()


def id_de(correo: str) -> int:
    return obtener_repositorio_usuarios().buscar_por_correo(correo).id


def conductor_demo() -> int:
    return id_de("conductor.demo@correo.com")


def asignar(cliente, id_vehiculo=18, rol="Administrador", **cuerpo):
    datos = {"id_conductor": conductor_demo(), "fecha_inicio": "2027-02-05", "fecha_fin": "2027-02-08", **cuerpo}
    datos = {k: v for k, v in datos.items() if v is not ...}
    return cliente.put(ruta(id_vehiculo), headers=encabezados(rol), json=datos)


# ── Caso 1 y Caso 3: asignación exitosa y estructura ────────────────────


def test_caso1_asignacion_exitosa(cliente: TestClient) -> None:
    respuesta = asignar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Conductor asignado al vehículo exitosamente",
        "errorCode": None,
        "data": {
            "id_vehiculo": 18,
            "placa": "ABC123",
            "id_conductor": conductor_demo(),
            "nombre_conductor": "Conductor Demo",
            "fecha_inicio": "2027-02-05",
            "fecha_fin": "2027-02-08",
            "estado_asignacion": "ASIGNADO",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = asignar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_vehiculo", "placa", "id_conductor", "nombre_conductor",
        "fecha_inicio", "fecha_fin", "estado_asignacion",
    }
    assert isinstance(data["id_vehiculo"], int) and isinstance(data["id_conductor"], int)
    for campo in ("placa", "nombre_conductor", "estado_asignacion"):
        assert isinstance(data[campo], str), campo
    for campo in ("fecha_inicio", "fecha_fin"):
        assert date.fromisoformat(data[campo]).isoformat() == data[campo]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: cruce de horario ────────────────────────────────────────────


def test_caso2_conductor_con_cruce_de_horario(cliente: TestClient) -> None:
    assert asignar(cliente).status_code == 200
    respuesta = asignar(cliente, 20, fecha_inicio="2027-02-06", fecha_fin="2027-02-07")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Error de disponibilidad: el conductor ya tiene una asignación en esa fecha y hora", "CONFLICT"
    )


def test_reemplazo_en_el_mismo_vehiculo_y_rango(cliente: TestClient) -> None:
    asignar(cliente)
    otro = id_de("conductor.otro@correo.com")
    respuesta = asignar(cliente, id_conductor=otro)

    assert respuesta.status_code == 200
    assert (respuesta.json()["data"]["id_conductor"], respuesta.json()["data"]["nombre_conductor"]) == (otro, "Conductor Otro")
    # El conductor reemplazado queda libre para otro vehículo en esas fechas.
    assert asignar(cliente, 20).status_code == 200


def test_otro_conductor_en_parte_del_rango_responde_409(cliente: TestClient) -> None:
    asignar(cliente)
    respuesta = asignar(cliente, id_conductor=id_de("conductor.otro@correo.com"), fecha_inicio="2027-02-07", fecha_fin="2027-02-10")
    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == "El vehículo ya tiene otro conductor asignado en parte de ese rango de fechas"


def test_vehiculo_inactivo_responde_409(cliente: TestClient) -> None:
    respuesta = asignar(cliente, 21)
    assert (respuesta.status_code, respuesta.json()["message"]) == (409, "El vehículo no está ACTIVO")


# ── Caso 4: sin conductor y demás 400 ───────────────────────────────────


def test_caso4_conductor_no_indicado(cliente: TestClient) -> None:
    respuesta = cliente.put(ruta(18), headers=encabezados(), json={"fecha_inicio": "2027-02-05", "fecha_fin": "2027-02-08"})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("Debe indicar el conductor a asignar", "BAD_REQUEST")


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"fecha_fin": "2027-02-01"}, "La fecha de fin no puede ser anterior a la fecha de inicio"),
        ({"fecha_inicio": None}, "Debe indicar la fecha de inicio y la fecha de fin"),
        ({"fecha_inicio": "05-02-2027"}, "La fecha de inicio debe tener el formato YYYY-MM-DD"),
    ],
)
def test_fechas_invalidas_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asignar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_conductor": "3"}, "El identificador del conductor debe ser un entero positivo"),
        ({"fecha_fin": 20270208}, "La fecha de fin debe tener el formato YYYY-MM-DD"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asignar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


def test_identificador_de_vehiculo_invalido(cliente: TestClient) -> None:
    respuesta = asignar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador del vehículo no es válido")


# ── 404 ─────────────────────────────────────────────────────────────────


def test_vehiculo_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = asignar(cliente, 9999)
    assert (respuesta.status_code, respuesta.json()["message"]) == (404, "No existe un vehículo con el identificador indicado")


@pytest.mark.parametrize("correo", ["cliente.activo@correo.com", "admin.demo@correo.com"])
def test_usuario_sin_rol_conductor_responde_404(cliente: TestClient, correo) -> None:
    respuesta = asignar(cliente, id_conductor=id_de(correo))
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        404, "No existe un conductor activo con el identificador indicado",
    )


def test_conductor_inexistente_responde_404(cliente: TestClient) -> None:
    assert asignar(cliente, id_conductor=99999).status_code == 404


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAsignacionConductorRepository):
        def registrar(self, asignacion):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_asignaciones_conductor] = proveer(RepositorioCaido())
    respuesta = asignar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible asignar el conductor al vehículo", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.put(ruta(18), json={"id_conductor": 3}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert asignar(cliente, rol=rol).status_code == 403


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_vehiculo}")]["put"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert cuerpo["$ref"].endswith("AsignarConductorRequest")
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["nombre_conductor"], exito["data"]["placa"]) == ("Carlos Rojas", "ABC123")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Debe indicar el conductor a asignar"
