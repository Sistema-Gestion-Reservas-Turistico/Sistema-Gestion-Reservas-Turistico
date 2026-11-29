from dataclasses import replace
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import (
    obtener_disponibilidad_hotel,
    obtener_repositorio_asignaciones_alojamiento,
    obtener_repositorio_paquetes,
)
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.main import app
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


CUERPO = {
    "id_alojamiento": 27,
    "tipo_habitacion": "DOBLE",
    "cantidad_habitaciones": 15,
    "fecha_ingreso": "2027-02-05",
    "fecha_salida": "2027-02-08",
}
SIN_HABITACIONES = (
    "El alojamiento no tiene habitaciones disponibles del tipo y cantidad "
    "solicitados para las fechas indicadas"
)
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
HOTEL_27 = Alojamiento(
    id_alojamiento=27,
    nombre="Hotel Aliado Central",
    direccion="Calle 21 # 15-30",
    id_municipio=63001,
    habitaciones=(
        HabitacionAlojamiento("SENCILLA", 10, 1, 120000),
        HabitacionAlojamiento("DOBLE", 20, 2, 180000),
        HabitacionAlojamiento("TRIPLE", 10, 3, 240000),
    ),
)


class AlojamientosFijos(AlojamientoRepository):
    def __init__(self, *alojamientos: Alojamiento) -> None:
        self._datos = {a.id_alojamiento: a for a in alojamientos}

    def crear(self, alojamiento):
        raise NotImplementedError

    def actualizar(self, alojamiento):
        raise NotImplementedError

    def obtener_por_id(self, id_alojamiento):
        return self._datos.get(id_alojamiento)


class DisponibilidadFija(DisponibilidadHotelService):
    """API_INT_DispoHotel simulada."""

    def __init__(self, libres: int = 100, falla: Exception | None = None) -> None:
        self.libres, self.falla = libres, falla

    def habitaciones_libres(self, id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida):
        if self.falla:
            raise self.falla
        return self.libres


def ruta(id_paquete) -> str:
    return f"/api/v1/paquetes/admin/{id_paquete}/alojamiento"


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


def proveer(repositorio):
    """Dependencia sin parámetros (FastAPI trataría un argumento como query)."""
    return lambda: repositorio


@pytest.fixture
def cliente():
    """Precondiciones del Caso 1: paquete 301 en BORRADOR y hotel 27 activo."""
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE_301)
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=302, nombre="Mismas fechas"))
    paquetes.crear_si_no_existe(replace(PAQUETE_301, id_paquete=304, nombre="Publicado", estado="PUBLICADO"))
    overrides = {
        obtener_repositorio_paquetes: paquetes,
        obtener_repositorio_alojamientos: AlojamientosFijos(
            HOTEL_27, replace(HOTEL_27, id_alojamiento=28, nombre="Cerrado", estado="INACTIVO")
        ),
        obtener_repositorio_asignaciones_alojamiento: InMemoryAsignacionAlojamientoRepository(),
    }
    app.dependency_overrides.clear()
    for dependencia, repositorio in overrides.items():
        app.dependency_overrides[dependencia] = proveer(repositorio)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def asignar(cliente: TestClient, id_paquete=301, rol="Administrador", **cambios):
    return cliente.post(ruta(id_paquete), headers=encabezados(rol), json={**CUERPO, **cambios})


# ── Caso 1 y Caso 3: asignación exitosa y estructura ────────────────────


def test_caso1_asignacion_exitosa_de_alojamiento(cliente: TestClient) -> None:
    respuesta = asignar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Alojamiento asignado al paquete exitosamente",
        "errorCode": None,
        "data": {
            "id_paquete": 301,
            "id_alojamiento": 27,
            "nombre_alojamiento": "Hotel Aliado Central",
            "tipo_habitacion": "DOBLE",
            "cantidad_habitaciones": 15,
            "fecha_ingreso": "2027-02-05",
            "fecha_salida": "2027-02-08",
            "noches": 3,
            "estado_asignacion": "ASIGNADO",
        },
    }


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = asignar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_paquete": int,
        "id_alojamiento": int,
        "nombre_alojamiento": str,
        "tipo_habitacion": str,
        "cantidad_habitaciones": int,
        "fecha_ingreso": str,
        "fecha_salida": str,
        "noches": int,
        "estado_asignacion": str,
    }
    assert set(cuerpo["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(cuerpo["data"][campo], tipo), campo
    for campo in ("fecha_ingreso", "fecha_salida"):
        assert date.fromisoformat(cuerpo["data"][campo]).isoformat() == cuerpo["data"][campo]
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


# ── Caso 2: habitaciones no disponibles ─────────────────────────────────


def test_caso2_solo_8_habitaciones_libres_responde_409(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_hotel] = lambda: DisponibilidadFija(libres=8)
    respuesta = asignar(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(SIN_HABITACIONES, "CONFLICT")


def test_habitaciones_tomadas_por_otro_paquete_responde_409(cliente: TestClient) -> None:
    # Con la disponibilidad real: el paquete 302 toma 12 de las 20 DOBLE.
    assert asignar(cliente, 302, cantidad_habitaciones=12).status_code == 201
    respuesta = asignar(cliente)

    assert respuesta.status_code == 409
    assert respuesta.json()["message"] == SIN_HABITACIONES


# ── Caso 4: fechas fuera del paquete y demás 400 ────────────────────────


def test_caso4_fechas_fuera_del_rango_del_paquete_responde_400(cliente: TestClient) -> None:
    respuesta = asignar(cliente, fecha_ingreso="2027-02-04", fecha_salida="2027-02-10")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Las fechas de alojamiento deben estar dentro de las fechas del paquete", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"fecha_salida": "2027-02-05"}, "La fecha de salida debe ser posterior a la fecha de ingreso"),
        ({"tipo_habitacion": "SUITE"}, "El tipo de habitación SUITE no es un valor activo de la categoría TIPO_HABITACION"),
        ({"cantidad_habitaciones": 0}, "La cantidad de habitaciones debe ser un entero mayor a 0"),
        ({"id_alojamiento": None}, "Debe indicar el alojamiento, el tipo de habitación, la cantidad de habitaciones y las fechas de ingreso y salida"),
    ],
)
def test_datos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asignar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "BAD_REQUEST")


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"cantidad_habitaciones": "quince"}, "La cantidad de habitaciones debe ser un entero mayor a 0"),
        ({"id_alojamiento": "27"}, "El identificador del alojamiento debe ser un entero positivo"),
        ({"fecha_ingreso": 20270205}, "La fecha de ingreso debe tener el formato YYYY-MM-DD"),
    ],
)
def test_tipos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = asignar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── Otras reglas (409 / 404) ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("id_paquete", "cambios", "mensaje"),
    [
        (304, {}, "El paquete ya no está en BORRADOR y no admite cambios en el alojamiento"),
        (301, {"tipo_habitacion": "FAMILIAR"}, "El alojamiento no ofrece habitaciones del tipo FAMILIAR"),
    ],
)
def test_reglas_de_conflicto_responden_409(cliente: TestClient, id_paquete, cambios, mensaje) -> None:
    respuesta = asignar(cliente, id_paquete, **cambios)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(mensaje, "CONFLICT")


@pytest.mark.parametrize(
    ("id_paquete", "cambios", "mensaje"),
    [
        (9999, {}, "No existe un paquete con el identificador indicado"),
        (301, {"id_alojamiento": 9999}, "No existe un alojamiento activo con el identificador indicado"),
        (301, {"id_alojamiento": 28}, "No existe un alojamiento activo con el identificador indicado"),
    ],
)
def test_recursos_inexistentes_responden_404(cliente: TestClient, id_paquete, cambios, mensaje) -> None:
    respuesta = asignar(cliente, id_paquete, **cambios)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(mensaje, "NOT_FOUND")


# ── Caso 5: falla de base de datos o de Alojamiento ─────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAsignacionAlojamientoRepository):
        def crear(self, asignacion, habitaciones_del_tipo):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_asignaciones_alojamiento] = proveer(RepositorioCaido())
    respuesta = asignar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible asignar el alojamiento al paquete", "SERVICE_UNAVAILABLE"
    )


def test_alojamiento_no_responde_503(cliente: TestClient) -> None:
    app.dependency_overrides[obtener_disponibilidad_hotel] = (
        lambda: DisponibilidadFija(falla=ConnectionError("Alojamiento caído"))
    )
    respuesta = asignar(cliente)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible asignar el alojamiento al paquete"


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(ruta(301), json=CUERPO).status_code == 401
    assert cliente.post(ruta(301), headers={"Authorization": "Bearer x"}, json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    respuesta = asignar(cliente, rol=rol)
    assert respuesta.status_code == 403
    assert respuesta.json()["errorCode"] == "FORBIDDEN"


# ── Flujo completo con los endpoints reales ─────────────────────────────


def test_flujo_completo_con_hotel_registrado_en_new02() -> None:
    app.dependency_overrides.clear()
    for cache in (obtener_repositorio_paquetes, obtener_repositorio_alojamientos,
                  obtener_repositorio_asignaciones_alojamiento):
        cache.cache_clear()
    try:
        with TestClient(app) as cliente:
            hotel = cliente.post(
                "/api/v1/alojamiento/admin",
                headers=encabezados(),
                json={
                    "nombre": "Hotel Aliado Central",
                    "direccion": "Calle 21 # 15-30",
                    "id_municipio": 63001,
                    "habitaciones": [
                        {"tipo_habitacion": "DOBLE", "cantidad": 20, "capacidad_personas": 2, "precio_noche": 180000},
                    ],
                },
            )
            assert hotel.status_code == 201
            # Paquete 303 sembrado: BORRADOR del 2027-06-01 al 2027-06-05.
            respuesta = asignar(
                cliente, 303,
                id_alojamiento=hotel.json()["data"]["id_alojamiento"],
                cantidad_habitaciones=10,
                fecha_ingreso="2027-06-01",
                fecha_salida="2027-06-05",
            )
            assert respuesta.status_code == 201
            assert respuesta.json()["data"]["noches"] == 4
    finally:
        for cache in (obtener_repositorio_paquetes, obtener_repositorio_alojamientos,
                      obtener_repositorio_asignaciones_alojamiento):
            cache.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_paquete}")]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert "API_INT_DispoHotel" in operacion["description"]
    ejemplo_201 = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (ejemplo_201["data"]["noches"], ejemplo_201["data"]["cantidad_habitaciones"]) == (3, 15)
    ejemplo_409 = operacion["responses"]["409"]["content"]["application/json"]["example"]
    assert ejemplo_409["message"] == SIN_HABITACIONES
    assert ejemplo_409["errorCode"] == "CONFLICT"
