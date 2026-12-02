from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import (
    obtener_repositorio_documentos_vehiculo,
    obtener_repositorio_vehiculos,
)
from app.domain.entities.ruta_transporte import Vehiculo
from app.main import app
from app.repositories.adapters.in_memory_documento_vehiculo_repository import (
    InMemoryDocumentoVehiculoRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import InMemoryVehiculoRepository
from app.services.security.jwt_tokens import crear_token_jwt
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia


CONDUCTOR = 7


def ruta(id_vehiculo) -> str:
    return f"/api/v1/transporte/vehiculos/{id_vehiculo}/documentos"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Conductor", id_usuario: int = CONDUCTOR) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def en_dias(dias: int) -> str:
    return (hoy_en_colombia() + timedelta(days=dias)).isoformat()


SOAT = {"tipo_documento": "SOAT", "numero_documento": "SOAT-2026-4471", "fecha_vencimiento": en_dias(141)}


@pytest.fixture
def cliente():
    """Precondición: el vehículo 18 es del conductor autenticado y no tiene SOAT."""
    vehiculos = InMemoryVehiculoRepository()
    vehiculos.crear_si_no_existe(Vehiculo(18, "ABC123", id_conductor=CONDUCTOR, capacidad=35))
    vehiculos.crear_si_no_existe(Vehiculo(20, "OTR001", id_conductor=8, capacidad=30))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_vehiculos] = proveer(vehiculos)
    app.dependency_overrides[obtener_repositorio_documentos_vehiculo] = proveer(InMemoryDocumentoVehiculoRepository())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, id_vehiculo=18, rol="Conductor", **cambios):
    return cliente.post(ruta(id_vehiculo), headers=encabezados(rol), json={**SOAT, **cambios})


# ── Caso 1 y Caso 3: registro exitoso y estructura ──────────────────────


def test_caso1_registro_exitoso_de_un_soat(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Documento del vehículo registrado exitosamente",
        "errorCode": None,
        "data": {
            "id_documento": 1,
            "id_vehiculo": 18,
            "tipo_documento": "SOAT",
            "numero_documento": "SOAT-2026-4471",
            "fecha_vencimiento": en_dias(141),
            "estado_documento": "VIGENTE",
            "dias_para_vencer": 141,
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_documento", "id_vehiculo", "tipo_documento", "numero_documento", "fecha_vencimiento", "estado_documento", "dias_para_vencer"}
    for campo in ("id_documento", "id_vehiculo", "dias_para_vencer"):
        assert isinstance(data[campo], int), campo
    for campo in ("tipo_documento", "numero_documento", "estado_documento"):
        assert isinstance(data[campo], str), campo
    assert date.fromisoformat(data["fecha_vencimiento"]).isoformat() == data["fecha_vencimiento"]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_documento_por_vencer(cliente: TestClient) -> None:
    data = registrar(cliente, fecha_vencimiento=en_dias(10)).json()["data"]
    assert (data["estado_documento"], data["dias_para_vencer"]) == ("POR_VENCER", 10)


# ── Caso 2: documento vigente duplicado ─────────────────────────────────


def test_caso2_documento_vigente_duplicado(cliente: TestClient) -> None:
    registrar(cliente)
    respuesta = registrar(cliente, fecha_vencimiento=en_dias(300))

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Ya existe un documento vigente de este tipo para el vehículo", "CONFLICT"
    )


# ── Caso 4: fecha de vencimiento pasada y demás 400 ─────────────────────


def test_caso4_fecha_de_vencimiento_pasada(cliente: TestClient) -> None:
    respuesta = registrar(cliente, fecha_vencimiento="2025-01-01")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "La fecha de vencimiento no puede ser anterior a la fecha actual", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"tipo_documento": "LICENCIA"}, "El tipo de documento debe ser SOAT, REVISION_TECNICOMECANICA o SEGURO"),
        ({"fecha_expedicion": en_dias(200)}, "La fecha de vencimiento no puede ser anterior a la fecha de expedición"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


def test_tipo_invalido_en_el_cuerpo_responde_400_en_espanol(cliente: TestClient) -> None:
    respuesta = registrar(cliente, fecha_vencimiento=20270315)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "La fecha_vencimiento debe tener el formato YYYY-MM-DD", "VALIDATION_ERROR"
    )


# ── 404: vehículo ajeno o inexistente ───────────────────────────────────


@pytest.mark.parametrize("id_vehiculo", [20, 9999])
def test_vehiculo_ajeno_o_inexistente_responde_404(cliente: TestClient, id_vehiculo) -> None:
    respuesta = registrar(cliente, id_vehiculo)
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un vehículo del conductor con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryDocumentoVehiculoRepository):
        def registrar(self, documento, hoy, dias_alerta):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_documentos_vehiculo] = proveer(RepositorioCaido())
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el documento del vehículo", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(ruta(18), json=SOAT).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Guía"])
def test_rol_distinto_de_conductor_responde_403(cliente: TestClient, rol) -> None:
    respuesta = registrar(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["message"] == "Solo un usuario con rol Conductor puede registrar documentos del vehículo"


# ── Con el conductor demo: un SOAT vencido saca al vehículo de HU-25 ────


def test_soat_vencido_impide_asignar_el_vehiculo(cliente: TestClient) -> None:
    from app.domain.entities.documento_vehiculo import DocumentoVehiculo

    app.dependency_overrides.clear()
    obtener_repositorio_documentos_vehiculo.cache_clear()
    try:
        with TestClient(app) as c:
            obtener_repositorio_documentos_vehiculo().registrar(
                DocumentoVehiculo(0, 1, "SOAT", "VIEJO", hoy_en_colombia() - timedelta(days=1)),
                date(2000, 1, 1), 30,
            )
            respuesta = c.post(
                "/api/v1/transporte/asignaciones",
                headers=encabezados("Administrador", 2),
                json={"id_vehiculo": 1, "id_paquete": 303, "id_ruta": 44},
            )
            assert (respuesta.status_code, respuesta.json()["message"]) == (
                409, "El vehículo no está disponible para las fechas del paquete",
            )
    finally:
        obtener_repositorio_documentos_vehiculo.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_vehiculo}")]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert cuerpo["$ref"].endswith("RegistrarDocumentoRequest")
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["fecha_vencimiento"], exito["data"]["dias_para_vencer"]) == ("2027-03-15", 141)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "La fecha de vencimiento no puede ser anterior a la fecha actual"
