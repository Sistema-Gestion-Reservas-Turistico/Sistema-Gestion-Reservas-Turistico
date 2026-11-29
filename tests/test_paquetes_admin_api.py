import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.paquetes import obtener_repositorio_paquetes
from app.main import app
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/paquetes/admin"

CUERPO_VALIDO = {
    "nombre": "Aventura en el Eje Cafetero",
    "descripcion": "Recorrido de cuatro días por fincas cafeteras",
    "id_destino": 15,
    "categoria": "AVENTURA",
    "nivel_exigencia": "MEDIO",
    "fecha_inicio": "2027-02-05",
    "fecha_fin": "2027-02-08",
    "cupo_maximo": 30,
    "condiciones": "Edad mínima 12 años",
}


def sin_timestamp(cuerpo: dict) -> dict:
    """Valida que exista el timestamp TECH-01 y lo quita para comparar."""
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    obtener_repositorio_paquetes.cache_clear()  # cada test empieza sin paquetes
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    obtener_repositorio_paquetes.cache_clear()


def crear(cliente: TestClient, **cambios):
    return cliente.post(RUTA, headers=encabezados(), json={**CUERPO_VALIDO, **cambios})


# ── Caso 1 y Caso 3: creación exitosa y estructura de la respuesta ──────


def test_caso1_creacion_exitosa_del_paquete_base(cliente: TestClient) -> None:
    respuesta = crear(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Paquete turístico estructurado exitosamente",
        "errorCode": None,
        "data": {
            "id_paquete": 1,
            "nombre": "Aventura en el Eje Cafetero",
            "id_destino": 15,
            "categoria": "AVENTURA",
            "nivel_exigencia": "MEDIO",
            "fecha_inicio": "2027-02-05",
            "fecha_fin": "2027-02-08",
            "duracion_dias": 4,
            "cupo_maximo": 30,
            "estado": "BORRADOR",
        },
    }


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    cuerpo = crear(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_paquete": int,
        "nombre": str,
        "id_destino": int,
        "categoria": str,
        "nivel_exigencia": str,
        "fecha_inicio": str,
        "fecha_fin": str,
        "duracion_dias": int,
        "cupo_maximo": int,
        "estado": str,
    }
    assert set(cuerpo["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(cuerpo["data"][campo], tipo), campo
    assert isinstance(cuerpo["message"], str)
    assert cuerpo["success"] is True


def test_paquete_queda_guardado_en_borrador(cliente: TestClient) -> None:
    id_paquete = crear(cliente).json()["data"]["id_paquete"]
    guardado = obtener_repositorio_paquetes().obtener_por_id(id_paquete)
    assert guardado.estado == "BORRADOR"
    assert guardado.visible_para_clientes is False
    assert guardado.condiciones == "Edad mínima 12 años"


# ── Caso 2: destino inexistente o inactivo ──────────────────────────────


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_caso2_destino_inexistente_o_inactivo_responde_404(
    cliente: TestClient, id_destino: int
) -> None:
    respuesta = crear(cliente, id_destino=id_destino)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existe un destino activo con el identificador indicado",
        "errorCode": "NOT_FOUND",
        "data": None,
    }


# ── Caso 4: fechas vacías y demás validaciones 400 ──────────────────────


def test_caso4_fechas_omitidas_responden_400(cliente: TestClient) -> None:
    cuerpo = {k: v for k, v in CUERPO_VALIDO.items() if k not in ("fecha_inicio", "fecha_fin")}
    respuesta = cliente.post(RUTA, headers=encabezados(), json=cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "Las fechas de inicio y fin son obligatorias",
        "errorCode": "BAD_REQUEST",
        "data": None,
    }


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"fecha_fin": "2027-02-01"}, "La fecha de fin no puede ser anterior a la fecha de inicio"),
        ({"cupo_maximo": 0}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"categoria": "PLAYA"}, "La categoría indicada no es un valor activo de tipo de turismo"),
        ({"nivel_exigencia": "EXTREMO"}, "El nivel de exigencia indicado no es un valor activo"),
        ({"fecha_inicio": "2027/02/05"}, "La fecha de inicio debe tener el formato YYYY-MM-DD"),
    ],
)
def test_reglas_de_negocio_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = crear(cliente, **cambios)

    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == mensaje
    assert respuesta.json()["errorCode"] == "BAD_REQUEST"
    assert respuesta.json()["data"] is None


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"cupo_maximo": "treinta"}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"cupo_maximo": 30.5}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"cupo_maximo": True}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"id_destino": "15"}, "El identificador del destino debe ser un entero positivo"),
        ({"fecha_inicio": 20270205}, "La fecha de inicio debe tener el formato YYYY-MM-DD"),
        ({"nombre": 123}, "El nombre del paquete debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = crear(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": mensaje,
        "errorCode": "VALIDATION_ERROR",
        "data": None,
    }


def test_cuerpo_que_no_es_json_responde_400(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA,
        headers={**encabezados(), "Content-Type": "application/json"},
        content="esto no es json",
    )
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El cuerpo de la solicitud no es un JSON válido"


# ── 409: duplicado por nombre y fechas ──────────────────────────────────


def test_mismo_nombre_y_fechas_responde_409(cliente: TestClient) -> None:
    assert crear(cliente).status_code == 201
    respuesta = crear(cliente, nombre="aventura en el eje cafetero")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "Ya existe un paquete turístico con el mismo nombre y las mismas fechas",
        "errorCode": "CONFLICT",
        "data": None,
    }
    # Con otras fechas sí se puede crear.
    assert crear(cliente, fecha_inicio="2027-03-05", fecha_fin="2027-03-08").status_code == 201


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPaqueteTuristicoRepository):
        def crear(self, paquete):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_paquetes] = RepositorioCaido
    respuesta = crear(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No fue posible estructurar el paquete turístico",
        "errorCode": "SERVICE_UNAVAILABLE",
        "data": None,
    }


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO_VALIDO).status_code == 401
    assert cliente.post(
        RUTA, headers={"Authorization": "Bearer invalido"}, json=CUERPO_VALIDO
    ).status_code == 401


def test_rol_distinto_de_administrador_responde_403(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados("Cliente"), json=CUERPO_VALIDO)
    assert respuesta.status_code == 403
    assert respuesta.json()["success"] is False


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    ejemplo_201 = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert ejemplo_201["message"] == "Paquete turístico estructurado exitosamente"
    assert ejemplo_201["data"]["duracion_dias"] == 4
    ejemplo_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == "Las fechas de inicio y fin son obligatorias"
    assert ejemplo_400["errorCode"] == "BAD_REQUEST"
