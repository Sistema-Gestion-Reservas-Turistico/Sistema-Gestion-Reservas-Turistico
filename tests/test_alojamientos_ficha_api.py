import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.destinos import obtener_repositorio_territorios
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.departamento import Departamento
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.entities.pais import Pais
from app.main import app
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.repositories.adapters.in_memory_territorio_repository import InMemoryTerritorioRepository
from app.services.security.jwt_tokens import crear_token_jwt


HOTEL = Alojamiento(
    27, "Hotel Aliado Central", "Calle 20 # 14-35", 63001,
    (
        HabitacionAlojamiento("SENCILLA", 10, 1, 120000.0),
        HabitacionAlojamiento("DOBLE", 30, 2, 180000.0),
    ),
    descripcion="Hotel en el centro de Armenia con acceso a rutas de café.",
    servicios=("WIFI", "PISCINA", "DESAYUNO"),
    imagenes=("https://cdn.example.com/hoteles/27/principal.jpg", "https://cdn.example.com/hoteles/27/lobby.jpg"),
)


def territorios_quindio() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_pais_si_no_existe(Pais(57, "Colombia"))
    repo.crear_departamento_si_no_existe(Departamento(63, 57, "Quindío"))
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63))
    return repo


def ruta(id_alojamiento) -> str:
    return f"/api/v1/alojamiento/catalogo/{id_alojamiento}"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(1, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: el alojamiento 27 existe y está activo; el 28 está inactivo."""
    alojamientos = InMemoryAlojamientoRepository()
    alojamientos.crear_si_no_existe(HOTEL)
    alojamientos.crear_si_no_existe(Alojamiento(28, "Inactivo", "Calle 1", 63001, (), estado="INACTIVO"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(alojamientos)
    app.dependency_overrides[obtener_repositorio_territorios] = proveer(territorios_quindio())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, id_alojamiento=27):
    return cliente.get(ruta(id_alojamiento), headers=encabezados())


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_ficha_de_un_alojamiento_activo(cliente: TestClient) -> None:
    respuesta = consultar(cliente)

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de ficha del alojamiento exitosa",
        "errorCode": None,
        "data": {
            "id_alojamiento": 27,
            "nombre": "Hotel Aliado Central",
            "descripcion": "Hotel en el centro de Armenia con acceso a rutas de café.",
            "direccion": "Calle 20 # 14-35",
            "municipio": "Armenia",
            "departamento": "Quindío",
            "servicios": ["WIFI", "PISCINA", "DESAYUNO"],
            "imagenes": ["https://cdn.example.com/hoteles/27/principal.jpg", "https://cdn.example.com/hoteles/27/lobby.jpg"],
            "total_habitaciones": 40,
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_alojamiento", "nombre", "descripcion", "direccion", "municipio",
        "departamento", "servicios", "imagenes", "total_habitaciones",
    }
    assert isinstance(data["id_alojamiento"], int) and isinstance(data["total_habitaciones"], int)
    for campo in ("nombre", "descripcion", "direccion", "municipio", "departamento"):
        assert isinstance(data[campo], str), campo
    assert isinstance(data["servicios"], list) and isinstance(data["imagenes"], list)
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: inexistente o inactivo ──────────────────────────────────────


@pytest.mark.parametrize("id_alojamiento", [9999, 28])
def test_caso2_inexistente_o_inactivo(cliente: TestClient, id_alojamiento) -> None:
    respuesta = consultar(cliente, id_alojamiento)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un alojamiento activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4 ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_alojamiento", ["abc", "0", "-3"])
def test_caso4_identificador_invalido(cliente: TestClient, id_alojamiento) -> None:
    respuesta = consultar(cliente, id_alojamiento)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El identificador del alojamiento no es válido", "BAD_REQUEST")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAlojamientoRepository):
        def obtener_por_id(self, id_alojamiento):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_alojamientos] = proveer(RepositorioCaido())
    respuesta = consultar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar la ficha del alojamiento", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad y convivencia con HU-34 / HU-35 ───────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(ruta(27)).status_code == 401


def test_las_rutas_de_servicios_y_habitaciones_siguen_funcionando(cliente: TestClient) -> None:
    assert cliente.get(f"{ruta(27)}/servicios", headers=encabezados()).status_code == 200
    assert cliente.get(f"{ruta(27)}/habitaciones", headers=encabezados()).status_code == 200


def test_demo_hotel_27() -> None:
    app.dependency_overrides.clear()
    with TestClient(app) as c:
        data = c.get(ruta(27), headers=encabezados()).json()["data"]
    assert (data["municipio"], data["departamento"], data["total_habitaciones"]) == ("Armenia", "Quindío", 40)
    assert data["servicios"] == ["WIFI", "PISCINA", "DESAYUNO"]


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_alojamiento}")]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["nombre"], exito["data"]["total_habitaciones"]) == ("Hotel Aliado Central", 40)
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El identificador del alojamiento no es válido"
