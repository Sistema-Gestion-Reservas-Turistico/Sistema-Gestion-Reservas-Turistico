from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import (
    obtener_repositorio_asignaciones_alojamiento,
    obtener_repositorio_paquetes,
    obtener_repositorio_tarifas_paquete,
    obtener_repositorio_tarifas_transporte,
    obtener_repositorio_vinculos_transporte,
)
from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.main import app
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_tarifa_transporte_repository import (
    InMemoryTarifaTransporteRepository,
)
from app.repositories.adapters.in_memory_tarifas_paquete_repository import InMemoryTarifasPaqueteRepository
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


INICIO, FIN = date(2027, 2, 5), date(2027, 2, 8)
PAQUETE_301 = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura en el Eje Cafetero",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=INICIO,
    fecha_fin=FIN,
    cupo_maximo=30,
    condiciones="",
)
HOTEL_27 = Alojamiento(
    id_alojamiento=27,
    nombre="Hotel Aliado Central",
    direccion="Calle 21 # 15-30",
    id_municipio=63001,
    habitaciones=(HabitacionAlojamiento("DOBLE", 20, 2, 200000.0),),
)
FALTAN_COMPONENTES = "El paquete no puede publicarse: faltan componentes obligatorios"


class AlojamientosFijos(AlojamientoRepository):
    def __init__(self, *alojamientos: Alojamiento) -> None:
        self.datos = {a.id_alojamiento: a for a in alojamientos}

    def crear(self, alojamiento):
        raise NotImplementedError

    def actualizar(self, alojamiento):
        raise NotImplementedError

    def obtener_por_id(self, id_alojamiento):
        return self.datos.get(id_alojamiento)


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/admin/{id_paquete}/publicar"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def proveer(repositorio):
    """Dependencia sin parámetros (FastAPI trataría un argumento como query)."""
    return lambda: repositorio


@pytest.fixture
def repos():
    """Paquete 301 en BORRADOR con transporte y alojamiento con tarifa."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Solo transporte"))
    vinculos = InMemoryVinculoTransporteRepository()
    vinculos.crear(VinculoTransporte(0, 301, 44, 18, INICIO, FIN))
    vinculos.crear(VinculoTransporte(0, 302, 44, 19, date(2027, 3, 1), date(2027, 3, 3)))
    asignaciones = InMemoryAsignacionAlojamientoRepository()
    asignaciones.crear(AsignacionAlojamiento(0, 301, 27, "DOBLE", 20, INICIO, FIN), 20)
    tarifas = InMemoryTarifaTransporteRepository()
    tarifas.definir_tarifa_dia(18, Decimal("1125000"))
    return {
        obtener_repositorio_paquetes: paquetes,
        obtener_repositorio_vinculos_transporte: vinculos,
        obtener_repositorio_asignaciones_alojamiento: asignaciones,
        obtener_repositorio_alojamientos: AlojamientosFijos(HOTEL_27),
        obtener_repositorio_tarifas_transporte: tarifas,
        # Sin tarifas NEW-07: el demo siembra unas para el 301 (HU-59) que aquí no aplican.
        obtener_repositorio_tarifas_paquete: InMemoryTarifasPaqueteRepository(),
    }


@pytest.fixture
def cliente(repos):
    app.dependency_overrides.clear()
    for dependencia, repositorio in repos.items():
        app.dependency_overrides[dependencia] = proveer(repositorio)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def publicar(cliente: TestClient, id_paquete=301, rol="Administrador"):
    return cliente.post(ruta(id_paquete), headers=encabezados(rol))


# ── Caso 1 y Caso 3: publicación exitosa y estructura ───────────────────


def test_caso1_publicacion_exitosa_con_precio_total(cliente: TestClient, repos) -> None:
    respuesta = publicar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Paquete publicado exitosamente",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "estado": "PUBLICADO",
            "desglose": {
                "costo_transporte": 4500000.0,
                "costo_alojamiento": 12000000.0,
                "costo_alimentacion": 0.0,
            },
            "subtotal": 16500000.0,
            "impuestos": 3135000.0,
            "total": 19635000.0,
        },
    }
    data = respuesta.json()["data"]
    assert data["subtotal"] == sum(data["desglose"].values())
    assert data["total"] == data["subtotal"] + data["impuestos"]
    assert repos[obtener_repositorio_paquetes].obtener_por_id(301).estado == "PUBLICADO"


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = publicar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    assert set(cuerpo["data"]) == {"id_paquete", "estado", "desglose", "subtotal", "impuestos", "total"}
    assert isinstance(cuerpo["data"]["id_paquete"], int)
    assert isinstance(cuerpo["data"]["estado"], str)
    assert set(cuerpo["data"]["desglose"]) == {"costo_transporte", "costo_alojamiento", "costo_alimentacion"}
    for valor in cuerpo["data"]["desglose"].values():
        assert isinstance(valor, float)
    for campo in ("subtotal", "impuestos", "total"):
        assert isinstance(cuerpo["data"][campo], float), campo
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


def test_publicado_aparece_en_el_catalogo_con_su_precio(cliente: TestClient) -> None:
    assert publicar(cliente).status_code == 200
    catalogo = cliente.get(
        "/api/v1/paquetes/catalogo", params={"categoria": "AVENTURA"}, headers=encabezados("Cliente")
    ).json()["data"]["paquetes"]
    assert [(p["id_paquete"], p["precio"]) for p in catalogo] == [(301, 19635000)]


def test_cambio_de_tarifa_antes_de_publicar_recalcula(cliente: TestClient, repos) -> None:
    repos[obtener_repositorio_tarifas_transporte].definir_tarifa_dia(18, Decimal("1000000"))
    data = publicar(cliente).json()["data"]
    assert data["desglose"]["costo_transporte"] == 4000000.0
    assert data["total"] == 19040000.0


# ── Caso 2: componentes faltantes ───────────────────────────────────────


def test_caso2_paquete_sin_alojamiento_responde_409(cliente: TestClient) -> None:
    respuesta = publicar(cliente, 302)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": FALTAN_COMPONENTES,
        "errorCode": "COMPONENTES_FALTANTES",
        "data": {"id_paquete": 302, "estado": "BORRADOR", "componentes_faltantes": ["ALOJAMIENTO"]},
    }


def test_vehiculo_sin_tarifa_responde_409(cliente: TestClient, repos) -> None:
    repos[obtener_repositorio_asignaciones_alojamiento].crear(
        AsignacionAlojamiento(0, 302, 27, "DOBLE", 5, date(2027, 3, 1), date(2027, 3, 3)), 20
    )
    respuesta = publicar(cliente, 302)  # el vehículo 19 no tiene tarifa

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El paquete no puede publicarse: faltan tarifas de componentes",
        "errorCode": "TARIFAS_FALTANTES",
        "data": {"id_paquete": 302, "estado": "BORRADOR", "componentes_sin_tarifa": ["TRANSPORTE"]},
    }


def test_ya_publicado_responde_409(cliente: TestClient) -> None:
    assert publicar(cliente).status_code == 200
    respuesta = publicar(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == {
        "success": False, "message": "El paquete ya está publicado", "errorCode": "CONFLICT", "data": None,
    }


def test_paquete_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = publicar(cliente, 9999)
    assert respuesta.status_code == 404
    assert respuesta.json()["message"] == "No existe un paquete con el identificador indicado"


# ── Caso 4: identificador inválido ──────────────────────────────────────


def test_caso4_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = publicar(cliente, "abc")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "El identificador del paquete no es válido",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPaqueteTuristicoRepository):
        def obtener_por_id(self, id_paquete):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_paquetes] = proveer(RepositorioCaido())
    respuesta = publicar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible calcular los costos y publicar el paquete",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(ruta(301)).status_code == 401
    assert cliente.post(ruta(301), headers={"Authorization": "Bearer x"}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    respuesta = publicar(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["errorCode"] == "FORBIDDEN"


# ── Flujo completo con los endpoints reales ─────────────────────────────


def test_flujo_completo_desde_el_borrador_hasta_el_catalogo() -> None:
    caches = (
        obtener_repositorio_paquetes, obtener_repositorio_alojamientos,
        obtener_repositorio_vinculos_transporte, obtener_repositorio_asignaciones_alojamiento,
        obtener_repositorio_tarifas_transporte, obtener_repositorio_vehiculos,
    )
    app.dependency_overrides.clear()
    for cache in caches:
        cache.cache_clear()
    admin = encabezados()
    try:
        with TestClient(app) as cliente:
            # HU-46: paquete en BORRADOR (cupo 15, 4 días).
            paquete = cliente.post("/api/v1/paquetes/admin", headers=admin, json={
                "nombre": "Ruta del Café", "id_destino": 15, "categoria": "CULTURAL",
                "nivel_exigencia": "BAJO", "fecha_inicio": "2027-08-10",
                "fecha_fin": "2027-08-13", "cupo_maximo": 15,
            }).json()["data"]["id_paquete"]
            # Antes de vincular nada no se puede publicar.
            assert cliente.post(ruta(paquete), headers=admin).json()["data"]["componentes_faltantes"] == [
                "TRANSPORTE", "ALOJAMIENTO",
            ]
            # HU-47: vehículo 1 sembrado (TUR123, 19 puestos, tarifa 350.000/día).
            assert cliente.post(f"/api/v1/paquetes/admin/{paquete}/transporte", headers=admin,
                                json={"id_ruta": 44, "id_vehiculo": 1}).status_code == 201
            # NEW-02 + HU-48: 8 habitaciones DOBLE a 150.000 por 3 noches.
            hotel = cliente.post("/api/v1/alojamiento/admin", headers=admin, json={
                "nombre": "Hotel Cafetal", "direccion": "Calle 1", "id_municipio": 63001,
                "habitaciones": [{"tipo_habitacion": "DOBLE", "cantidad": 10,
                                  "capacidad_personas": 2, "precio_noche": 150000}],
            }).json()["data"]["id_alojamiento"]
            assert cliente.post(f"/api/v1/paquetes/admin/{paquete}/alojamiento", headers=admin, json={
                "id_alojamiento": hotel, "tipo_habitacion": "DOBLE", "cantidad_habitaciones": 8,
                "fecha_ingreso": "2027-08-10", "fecha_salida": "2027-08-13",
            }).status_code == 201

            # HU-50: 350.000 x 4 + 150.000 x 8 x 3 = 1.400.000 + 3.600.000.
            data = cliente.post(ruta(paquete), headers=admin).json()["data"]
            assert data["subtotal"] == 5000000.0
            assert (data["impuestos"], data["total"]) == (950000.0, 5950000.0)

            # HU-51: ahora aparece en el catálogo.
            catalogo = cliente.get("/api/v1/paquetes/catalogo", params={"categoria": "CULTURAL"},
                                   headers=encabezados("Cliente")).json()["data"]["paquetes"]
            assert [(p["id_paquete"], p["precio"]) for p in catalogo] == [(paquete, 5950000)]
            # Publicado: ya no admite cambios de transporte (HU-47).
            assert cliente.post(f"/api/v1/paquetes/admin/{paquete}/transporte", headers=admin,
                                json={"id_ruta": 44, "id_vehiculo": 2}).status_code == 409
    finally:
        for cache in caches:
            cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_paquete}")]["post"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    assert "requestBody" not in operacion
    ejemplo_200 = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert ejemplo_200["message"] == "Paquete publicado exitosamente"
    assert (ejemplo_200["data"]["subtotal"], ejemplo_200["data"]["total"]) == (19500000, 23205000)
    ejemplos_409 = operacion["responses"]["409"]["content"]["application/json"]["examples"]
    faltantes = ejemplos_409["componentes_faltantes"]["value"]
    assert faltantes["message"] == FALTAN_COMPONENTES
    assert faltantes["errorCode"] == "COMPONENTES_FALTANTES"
    assert faltantes["data"]["componentes_faltantes"] == ["ALOJAMIENTO"]
