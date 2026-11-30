from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import (
    obtener_disponibilidad_vehiculo,
    obtener_repositorio_paquetes,
    obtener_repositorio_vinculos_transporte,
)
from app.api.dependencies.transporte_rutas import (
    obtener_repositorio_rutas,
    obtener_repositorio_vehiculos,
)
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.ruta_transporte import RutaTransporte, Vehiculo
from app.domain.interfaces.vinculo_transporte import DisponibilidadVehiculoService
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/transporte/asignaciones"
CUERPO = {"id_vehiculo": 18, "id_paquete": 301, "id_ruta": 44}
PAQUETE_301 = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura en el Eje Cafetero",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 2, 5),
    fecha_fin=date(2027, 2, 8),
    cupo_maximo=30,
    condiciones="",
)


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


class DisponibilidadFija(DisponibilidadVehiculoService):
    """API_INT_DispoVehiculo simulada."""

    def __init__(self, disponible: bool = True, falla: Exception | None = None) -> None:
        self.disponible, self.falla = disponible, falla

    def esta_disponible(self, id_vehiculo, fecha_inicio, fecha_fin):
        if self.falla:
            raise self.falla
        return self.disponible


@pytest.fixture
def repos():
    """Precondiciones del Caso 1: vehículo 18 (35 puestos), paquete 301 (cupo 30) y ruta 44."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Cruce", fecha_inicio=date(2027, 2, 7), fecha_fin=date(2027, 2, 10)))
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=304, nombre="Publicado", estado="PUBLICADO"))
    rutas = InMemoryRutaTransporteRepository()
    rutas.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", id_destino=15))
    vehiculos = InMemoryVehiculoRepository()
    vehiculos.crear_si_no_existe(Vehiculo(18, "ABC123", capacidad=35))
    vehiculos.crear_si_no_existe(Vehiculo(20, "MIN001", capacidad=19))
    vehiculos.crear_si_no_existe(Vehiculo(21, "OFF001", capacidad=40, estado="INACTIVO"))
    return {
        obtener_repositorio_paquetes: paquetes,
        obtener_repositorio_rutas: rutas,
        obtener_repositorio_vehiculos: vehiculos,
        obtener_repositorio_vinculos_transporte: InMemoryVinculoTransporteRepository(),
    }


@pytest.fixture
def cliente(repos):
    app.dependency_overrides.clear()
    for dependencia, repo in repos.items():
        app.dependency_overrides[dependencia] = proveer(repo)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def asignar(cliente: TestClient, rol: str = "Administrador", **cambios):
    return cliente.post(RUTA, headers=encabezados(rol), json={**CUERPO, **cambios})


def usar_disponibilidad(disponibilidad: DisponibilidadVehiculoService) -> None:
    app.dependency_overrides[obtener_disponibilidad_vehiculo] = proveer(disponibilidad)


# ── Caso 1 y Caso 3: asignación exitosa y estructura ────────────────────


def test_caso1_asignacion_exitosa(cliente: TestClient) -> None:
    respuesta = asignar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Vehículo asignado al paquete y a la ruta exitosamente",
        "errorCode": None,
        "data": {
            "id_asignacion": 1,
            "id_vehiculo": 18,
            "placa": "ABC123",
            "id_paquete": 301,
            "id_ruta": 44,
            "fecha_inicio": "2027-02-05",
            "fecha_fin": "2027-02-08",
            "estado": "ASIGNADO",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = asignar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_asignacion", "id_vehiculo", "placa", "id_paquete", "id_ruta",
        "fecha_inicio", "fecha_fin", "estado",
    }
    for campo in ("id_asignacion", "id_vehiculo", "id_paquete", "id_ruta"):
        assert isinstance(data[campo], int), campo
    for campo in ("placa", "estado"):
        assert isinstance(data[campo], str), campo
    for campo in ("fecha_inicio", "fecha_fin"):
        assert date.fromisoformat(data[campo]).isoformat() == data[campo]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: vehículo no disponible ──────────────────────────────────────


def test_caso2_api_int_dispo_vehiculo_reporta_ocupado(cliente: TestClient) -> None:
    usar_disponibilidad(DisponibilidadFija(disponible=False))
    respuesta = asignar(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El vehículo no está disponible para las fechas del paquete", "CONFLICT"
    )


def test_caso2_ocupado_por_otro_paquete_en_fechas_que_se_cruzan(cliente: TestClient) -> None:
    assert asignar(cliente).status_code == 201
    respuesta = asignar(cliente, id_paquete=302)

    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == "El vehículo no está disponible para las fechas del paquete"


# ── Demás 409 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_vehiculo": 20}, "La capacidad del vehículo (19) es menor que el cupo máximo del paquete (30)"),
        ({"id_vehiculo": 21}, "El vehículo no está ACTIVO"),
        ({"id_paquete": 304}, "El paquete ya no está en BORRADOR y no admite cambios en el transporte"),
    ],
)
def test_reglas_que_responden_409(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asignar(cliente, **cambios)
    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(mensaje, "CONFLICT")


def test_asignacion_duplicada_responde_409(cliente: TestClient) -> None:
    asignar(cliente)
    respuesta = asignar(cliente)
    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == "El vehículo ya está vinculado a este paquete"


def test_hu47_ve_la_asignacion_de_hu25(cliente: TestClient) -> None:
    asignar(cliente)
    respuesta = cliente.post(
        "/api/v1/paquetes/admin/301/transporte",
        headers=encabezados(),
        json={"id_ruta": 44, "id_vehiculo": 18},
    )
    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == "El vehículo ya está vinculado a este paquete"


# ── Caso 4: cuerpo incompleto y demás 400 ───────────────────────────────


def test_caso4_cuerpo_sin_id_ruta(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(), json={"id_vehiculo": 18, "id_paquete": 301})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Debe indicar el vehículo, el paquete y la ruta", "BAD_REQUEST"
    )


@pytest.mark.parametrize("cuerpo", [{}, {"id_ruta": 44}, {"id_vehiculo": 18, "id_paquete": None, "id_ruta": 44}])
def test_cualquier_campo_faltante_responde_400(cliente: TestClient, cuerpo) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(), json=cuerpo)
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "Debe indicar el vehículo, el paquete y la ruta"


@pytest.mark.parametrize("cambios", [{"id_vehiculo": "18"}, {"id_paquete": 1.5}, {"id_ruta": 0}, {"id_ruta": True}])
def test_identificadores_invalidos_responden_400_en_espanol(cliente: TestClient, cambios) -> None:
    respuesta = asignar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == (
        "Los identificadores del vehículo, el paquete y la ruta deben ser enteros positivos"
    )


def test_cuerpo_que_no_es_json_responde_400(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA, headers={**encabezados(), "Content-Type": "application/json"}, content="{"
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El cuerpo de la solicitud no es un JSON válido"


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_paquete": 999}, "No existe un paquete con el identificador indicado"),
        ({"id_vehiculo": 999}, "No existe un vehículo con el identificador indicado"),
    ],
)
def test_paquete_o_vehiculo_inexistente_responde_404(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asignar(cliente, **cambios)
    assert respuesta.status_code == 404
    assert respuesta.json()["message"] == mensaje


def test_ruta_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = asignar(cliente, id_ruta=999)
    assert respuesta.status_code == 404
    assert respuesta.json()["success"] is False


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryVinculoTransporteRepository):
        def crear(self, vinculo):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_vinculos_transporte] = proveer(RepositorioCaido())
    respuesta = asignar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible asignar el vehículo al paquete", "SERVICE_UNAVAILABLE"
    )


def test_api_int_dispo_vehiculo_sin_respuesta_responde_503(cliente: TestClient) -> None:
    usar_disponibilidad(DisponibilidadFija(falla=TimeoutError()))
    respuesta = asignar(cliente)
    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible asignar el vehículo al paquete"


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert asignar(cliente, rol=rol).status_code == 403


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert "API_INT_DispoVehiculo" in operacion["description"]
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["placa"], exito["data"]["id_paquete"], exito["data"]["id_ruta"]) == ("ABC123", 301, 44)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Debe indicar el vehículo, el paquete y la ruta"
