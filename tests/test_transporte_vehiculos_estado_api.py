from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_vinculos_transporte
from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.domain.entities.ruta_transporte import Vehiculo
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.main import app
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


CONDUCTOR = 7
OTRO_CONDUCTOR = 8
INACTIVAR = {"estado": "INACTIVO", "motivo": "Mantenimiento preventivo"}


def ruta(id_vehiculo) -> str:
    return f"/api/v1/transporte/vehiculos/{id_vehiculo}/estado"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Conductor", id_usuario: int = CONDUCTOR) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def vehiculos() -> InMemoryVehiculoRepository:
    """Precondiciones: el 18 es del conductor autenticado; el 20, de otro."""
    repo = InMemoryVehiculoRepository()
    repo.crear_si_no_existe(Vehiculo(18, "ABC123", id_conductor=CONDUCTOR, capacidad=35))
    repo.crear_si_no_existe(Vehiculo(20, "OTR001", id_conductor=OTRO_CONDUCTOR, capacidad=35))
    return repo


@pytest.fixture
def vinculos() -> InMemoryVinculoTransporteRepository:
    return InMemoryVinculoTransporteRepository()


@pytest.fixture
def cliente(vehiculos, vinculos):
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_vehiculos] = proveer(vehiculos)
    app.dependency_overrides[obtener_repositorio_vinculos_transporte] = proveer(vinculos)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def cambiar(cliente: TestClient, id_vehiculo=18, cuerpo=None, **encabezado):
    return cliente.patch(ruta(id_vehiculo), headers=encabezados(**encabezado), json=INACTIVAR if cuerpo is None else cuerpo)


# ── Caso 1 y Caso 3: inactivación exitosa y estructura ──────────────────


def test_caso1_inactivacion_exitosa(cliente: TestClient) -> None:
    respuesta = cambiar(cliente)

    assert respuesta.status_code == 200
    cuerpo = sin_timestamp(respuesta.json())
    fecha = cuerpo["data"].pop("fecha_actualizacion")
    assert cuerpo == {
        "success": True,
        "message": "Estado del vehículo actualizado exitosamente",
        "errorCode": None,
        "data": {
            "id_vehiculo": 18,
            "placa": "ABC123",
            "estado": "INACTIVO",
            "motivo": "Mantenimiento preventivo",
        },
    }
    assert fecha.endswith("-05:00")


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = cambiar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_vehiculo", "placa", "estado", "motivo", "fecha_actualizacion"}
    assert isinstance(data["id_vehiculo"], int)
    for campo in ("placa", "estado", "motivo", "fecha_actualizacion"):
        assert isinstance(data[campo], str), campo
    assert datetime.fromisoformat(data["fecha_actualizacion"]).tzinfo is not None
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_reactivar_y_sin_cambios(cliente: TestClient) -> None:
    cambiar(cliente)
    activo = cambiar(cliente, cuerpo={"estado": "ACTIVO"})
    assert (activo.status_code, activo.json()["data"]["estado"]) == (200, "ACTIVO")

    repetido = cambiar(cliente, cuerpo={"estado": "ACTIVO"})
    assert repetido.status_code == 200
    assert repetido.json()["message"] == "El vehículo ya se encontraba en el estado solicitado (sin cambios)"
    assert repetido.json()["success"] is True


def test_el_cambio_queda_guardado(cliente: TestClient, vehiculos) -> None:
    cambiar(cliente)
    assert vehiculos.obtener_por_id(18).estado == "INACTIVO"


# ── Caso 2: vehículo ajeno ──────────────────────────────────────────────


def test_caso2_vehiculo_ajeno_responde_403(cliente: TestClient, vehiculos) -> None:
    respuesta = cambiar(cliente, 20, {"estado": "INACTIVO"})

    assert respuesta.status_code == 403
    assert sin_timestamp(respuesta.json()) == error(
        "El vehículo no está asignado al conductor autenticado", "FORBIDDEN"
    )
    assert vehiculos.obtener_por_id(20).estado == "ACTIVO"


# ── Caso 4: estado inválido y demás 400 ─────────────────────────────────


def test_caso4_estado_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, cuerpo={"estado": "ROTO"})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El estado debe ser ACTIVO o INACTIVO", "BAD_REQUEST"
    )


@pytest.mark.parametrize("cuerpo", [{}, {"motivo": "x"}, {"estado": None}])
def test_estado_faltante_responde_400(cliente: TestClient, cuerpo) -> None:
    respuesta = cambiar(cliente, cuerpo=cuerpo)
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El estado debe ser ACTIVO o INACTIVO"


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ({"estado": 5}, "El estado debe ser ACTIVO o INACTIVO"),
        ({"estado": "INACTIVO", "motivo": 123}, "El motivo debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cuerpo, mensaje) -> None:
    respuesta = cambiar(cliente, cuerpo=cuerpo)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


def test_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, "abc")
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El identificador del vehículo no es válido"


def test_vehiculo_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = cambiar(cliente, 999)
    assert respuesta.status_code == 404
    assert respuesta.json()["message"] == "No existe un vehículo con el identificador indicado"


# ── 409: viajes programados ─────────────────────────────────────────────


def test_con_viajes_programados_responde_409(cliente: TestClient, vinculos, vehiculos) -> None:
    vinculos.crear(VinculoTransporte(0, 301, 44, 18, date(2099, 2, 5), date(2099, 2, 8)))
    respuesta = cambiar(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El vehículo tiene viajes programados y no puede inactivarse", "CONFLICT"
    )
    assert vehiculos.obtener_por_id(18).estado == "ACTIVO"


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryVehiculoRepository):
        def obtener_por_id(self, id_vehiculo):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_vehiculos] = proveer(RepositorioCaido())
    respuesta = cambiar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible actualizar el estado del vehículo", "SERVICE_UNAVAILABLE"
    )


def test_falla_al_guardar_responde_503(cliente: TestClient, vehiculos) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    vehiculos.actualizar_estado = caer

    respuesta = cambiar(cliente)
    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible actualizar el estado del vehículo"


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.patch(ruta(18), json=INACTIVAR).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador"])
def test_rol_distinto_de_conductor_responde_403(cliente: TestClient, rol) -> None:
    respuesta = cambiar(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["message"] == (
        "Solo un usuario con rol Conductor puede cambiar el estado del vehículo"
    )


def test_el_mapa_conserva_su_mensaje_de_rol(cliente: TestClient) -> None:
    respuesta = cliente.get("/api/v1/transporte/rutas/44/mapa", headers=encabezados("Cliente"))
    assert respuesta.json()["message"] == (
        "Solo un usuario con rol Conductor puede consultar el mapa de la ruta"
    )


# ── Integración con HU-25 y con los datos demo ──────────────────────────


def test_vehiculo_inactivo_no_se_asigna_a_paquetes() -> None:
    """Con los repositorios reales: conductor.demo inactiva el vehículo 1."""
    app.dependency_overrides.clear()
    obtener_repositorio_vehiculos.cache_clear()
    obtener_repositorio_vinculos_transporte.cache_clear()
    try:
        with TestClient(app) as test_client:
            token = test_client.post(
                "/api/v1/auth/login",
                json={"correo": "conductor.demo@correo.com", "password": "Viaje2026"},
            ).json()["data"]["token"]
            conductor = {"Authorization": f"Bearer {token}"}

            assert test_client.patch(ruta(2), headers=conductor, json=INACTIVAR).status_code == 403
            assert test_client.patch(ruta(1), headers=conductor, json=INACTIVAR).status_code == 200

            asignacion = test_client.post(
                "/api/v1/transporte/asignaciones",
                headers=encabezados("Administrador", 1),
                json={"id_vehiculo": 1, "id_paquete": 303, "id_ruta": 44},
            )
            assert asignacion.status_code == 409
            assert asignacion.json()["message"] == "El vehículo no está ACTIVO"
    finally:
        obtener_repositorio_vehiculos.cache_clear()
        obtener_repositorio_vinculos_transporte.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_vehiculo}")]["patch"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    exito = ejemplos["actualizado"]["value"]
    assert (exito["data"]["placa"], exito["data"]["estado"], exito["data"]["motivo"]) == (
        "ABC123", "INACTIVO", "Mantenimiento preventivo",
    )
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El estado debe ser ACTIVO o INACTIVO"
