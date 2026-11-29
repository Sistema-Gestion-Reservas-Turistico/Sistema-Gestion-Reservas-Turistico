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


CUERPO = {"id_ruta": 44, "id_vehiculo": 18}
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


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/admin/{id_paquete}/transporte"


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
    """Precondiciones del Caso 1: paquete 301, vehículo 18 y ruta 44."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Mismas fechas"))
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=304, nombre="Publicado", estado="PUBLICADO"))
    vehiculos = InMemoryVehiculoRepository()
    vehiculos.crear_si_no_existe(
        Vehiculo(18, "ABC123", marca="Chevrolet", modelo_anio=2023, capacidad=35, tipo_vehiculo="BUS")
    )
    vehiculos.crear_si_no_existe(Vehiculo(20, "MIN001", capacidad=19))
    rutas = InMemoryRutaTransporteRepository()
    rutas.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", id_destino=15))
    return {
        obtener_repositorio_paquetes: paquetes,
        obtener_repositorio_vehiculos: vehiculos,
        obtener_repositorio_rutas: rutas,
        obtener_repositorio_vinculos_transporte: InMemoryVinculoTransporteRepository(),
    }


@pytest.fixture
def cliente(repos):
    app.dependency_overrides.clear()
    for dependencia, repositorio in repos.items():
        app.dependency_overrides[dependencia] = proveer(repositorio)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def proveer(repositorio):
    """Dependencia sin parámetros (FastAPI trataría un argumento como query)."""
    return lambda: repositorio


def vincular(cliente: TestClient, id_paquete=301, cuerpo=None, rol="Administrador"):
    return cliente.post(ruta(id_paquete), headers=encabezados(rol), json=CUERPO if cuerpo is None else cuerpo)


# ── Caso 1 y Caso 3: vinculación exitosa y estructura ───────────────────


def test_caso1_vinculacion_exitosa_de_ruta_y_vehiculo(cliente: TestClient) -> None:
    respuesta = vincular(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Componente de transporte vinculado al paquete exitosamente",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "id_ruta": 44,
            "id_vehiculo": 18,
            "placa": "ABC123",
            "capacidad": 35,
            "fecha_inicio": "2027-02-05",
            "fecha_fin": "2027-02-08",
            "estado_vinculo": "ASIGNADO",
        },
    }


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = vincular(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_paquete": int,
        "id_ruta": int,
        "id_vehiculo": int,
        "placa": str,
        "capacidad": int,
        "fecha_inicio": str,
        "fecha_fin": str,
        "estado_vinculo": str,
    }
    assert set(cuerpo["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(cuerpo["data"][campo], tipo), campo
    for campo in ("fecha_inicio", "fecha_fin"):
        assert date.fromisoformat(cuerpo["data"][campo]).isoformat() == cuerpo["data"][campo]
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


# ── Caso 2: vehículo no disponible ──────────────────────────────────────


def test_caso2_vehiculo_reportado_ocupado_responde_409(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_vehiculo] = lambda: DisponibilidadFija(False)
    respuesta = vincular(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "El vehículo no está disponible para las fechas del paquete", "CONFLICT"
    )


def test_vehiculo_asignado_a_otro_paquete_en_las_mismas_fechas(cliente: TestClient) -> None:
    # Con la disponibilidad real: el 18 queda ocupado por el paquete 301.
    assert vincular(cliente, 301).status_code == 201
    respuesta = vincular(cliente, 302)

    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == "El vehículo no está disponible para las fechas del paquete"


# ── Otras reglas (409 / 404) ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("id_paquete", "cuerpo", "mensaje"),
    [
        (304, CUERPO, "El paquete ya no está en BORRADOR y no admite cambios en el transporte"),
        (301, {"id_ruta": 44, "id_vehiculo": 20}, "La capacidad del vehículo (19) es menor que el cupo máximo del paquete (30)"),
    ],
)
def test_reglas_de_conflicto_responden_409(cliente: TestClient, id_paquete, cuerpo, mensaje) -> None:
    respuesta = vincular(cliente, id_paquete, cuerpo)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(mensaje, "CONFLICT")


def test_mismo_vehiculo_dos_veces_responde_409(cliente: TestClient) -> None:
    assert vincular(cliente).status_code == 201
    respuesta = vincular(cliente)

    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == "El vehículo ya está vinculado a este paquete"


@pytest.mark.parametrize(
    ("id_paquete", "cuerpo", "mensaje"),
    [
        (9999, CUERPO, "No existe un paquete con el identificador indicado"),
        (301, {"id_ruta": 9999, "id_vehiculo": 18}, "No existe una ruta con el identificador indicado"),
        (301, {"id_ruta": 44, "id_vehiculo": 9999}, "No existe un vehículo con el identificador indicado"),
    ],
)
def test_recursos_inexistentes_responden_404(cliente: TestClient, id_paquete, cuerpo, mensaje) -> None:
    respuesta = vincular(cliente, id_paquete, cuerpo)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(mensaje, "NOT_FOUND")


# ── Caso 4: cuerpo incompleto y demás 400 ───────────────────────────────


@pytest.mark.parametrize("cuerpo", [{"id_ruta": 44}, {"id_vehiculo": 18}, {}])
def test_caso4_cuerpo_incompleto_responde_400(cliente: TestClient, cuerpo) -> None:
    respuesta = vincular(cliente, cuerpo=cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Debe indicar la ruta y el vehículo a vincular", "BAD_REQUEST"
    )


@pytest.mark.parametrize("cuerpo", [{"id_ruta": "44", "id_vehiculo": 18}, {"id_ruta": 44, "id_vehiculo": 18.5}])
def test_identificadores_con_tipo_invalido_responden_400(cliente: TestClient, cuerpo) -> None:
    respuesta = vincular(cliente, cuerpo=cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Los identificadores de la ruta y del vehículo deben ser enteros positivos",
        "VALIDATION_ERROR",
    )


def test_identificador_de_paquete_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = vincular(cliente, "abc")
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El identificador del paquete no es válido"


# ── Caso 5: falla de base de datos o de Transporte ──────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryVinculoTransporteRepository):
        def crear(self, vinculo):
            raise ConnectionError("BD no disponible")

    caido = RepositorioCaido()
    app.dependency_overrides[obtener_repositorio_vinculos_transporte] = lambda: caido
    respuesta = vincular(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible vincular el transporte al paquete", "SERVICE_UNAVAILABLE"
    )


def test_transporte_no_responde_503(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_vehiculo] = (
        lambda: DisponibilidadFija(falla=ConnectionError("Transporte caído"))
    )
    respuesta = vincular(cliente)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible vincular el transporte al paquete"


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(ruta(301), json=CUERPO).status_code == 401
    assert cliente.post(ruta(301), headers={"Authorization": "Bearer x"}, json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    respuesta = vincular(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["errorCode"] == "FORBIDDEN"


# ── Con los datos de demostración (prueba manual en Swagger) ────────────


def test_datos_de_demostracion_permiten_probar_en_swagger() -> None:
    app.dependency_overrides.clear()
    for cache in (obtener_repositorio_paquetes, obtener_repositorio_vehiculos,
                  obtener_repositorio_rutas, obtener_repositorio_vinculos_transporte):
        cache.cache_clear()
    with TestClient(app) as cliente:
        # Paquete 303 (BORRADOR, cupo 10) + vehículo 1 (TUR123, capacidad 19) + ruta 44.
        respuesta = vincular(cliente, 303, {"id_ruta": 44, "id_vehiculo": 1})
        assert respuesta.status_code == 201
        assert respuesta.json()["data"]["placa"] == "TUR123"
        # El paquete 301 sembrado está PUBLICADO.
        assert vincular(cliente, 301, {"id_ruta": 44, "id_vehiculo": 1}).status_code == 409
    for cache in (obtener_repositorio_paquetes, obtener_repositorio_vinculos_transporte):
        cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_paquete}")]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert "API_INT_DispoVehiculo" in operacion["description"]
    ejemplo_201 = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert ejemplo_201["data"]["estado_vinculo"] == "ASIGNADO"
    assert ejemplo_201["data"]["placa"] == "ABC123"
    ejemplo_409 = operacion["responses"]["409"]["content"]["application/json"]["example"]
    assert ejemplo_409["message"] == "El vehículo no está disponible para las fechas del paquete"
    assert ejemplo_409["errorCode"] == "CONFLICT"
