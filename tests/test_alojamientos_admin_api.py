import copy

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.destinos import obtener_repositorio_territorios
from app.domain.entities.municipio import MunicipioTerritorial
from app.main import app
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/alojamiento/admin"

CUERPO_VALIDO = {
    "nombre": "Hotel Aliado Central",
    "descripcion": "Hotel en el centro de Armenia",
    "direccion": "Calle 21 # 15-30",
    "id_municipio": 63001,
    "latitud": 4.5339,
    "longitud": -75.6811,
    "servicios": ["WIFI", "PISCINA"],
    "habitaciones": [
        {"tipo_habitacion": "SENCILLA", "cantidad": 10, "capacidad_personas": 1, "precio_noche": 120000},
        {"tipo_habitacion": "DOBLE", "cantidad": 20, "capacidad_personas": 2, "precio_noche": 180000},
        {"tipo_habitacion": "TRIPLE", "cantidad": 10, "capacidad_personas": 3, "precio_noche": 240000},
    ],
    "imagenes": ["https://almacenamiento.ejemplo.com/alojamientos/1.jpg"],
}


def territorios_de_prueba() -> InMemoryTerritorioRepository:
    """Armenia y Salento habilitados; Calarcá deshabilitado."""
    repo = InMemoryTerritorioRepository()
    for municipio in (
        MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63),
        MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63),
        MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False),
    ):
        repo.crear_municipio_si_no_existe(municipio)
    return repo


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    obtener_repositorio_alojamientos.cache_clear()
    # Territorio propio: otras pruebas cambian la disponibilidad compartida.
    territorios = territorios_de_prueba()
    app.dependency_overrides[obtener_repositorio_territorios] = lambda: territorios
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    obtener_repositorio_alojamientos.cache_clear()


def cuerpo(**cambios) -> dict:
    return {**copy.deepcopy(CUERPO_VALIDO), **cambios}


def registrar(cliente: TestClient, **cambios):
    return cliente.post(RUTA, headers=encabezados(), json=cuerpo(**cambios))


def editar(cliente: TestClient, id_alojamiento, **cambios):
    return cliente.put(f"{RUTA}/{id_alojamiento}", headers=encabezados(), json=cuerpo(**cambios))


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


# ── Caso 1 y Caso 3: registro exitoso y estructura ──────────────────────


def test_caso1_registro_exitoso_de_un_hotel(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Alojamiento registrado exitosamente",
        "errorCode": None,
        "data": {
            "id_alojamiento": 1,
            "nombre": "Hotel Aliado Central",
            "id_municipio": 63001,
            "total_habitaciones": 40,
            "tipos_habitacion": ["SENCILLA", "DOBLE", "TRIPLE"],
            "estado": "ACTIVO",
        },
    }
    guardado = obtener_repositorio_alojamientos().obtener_por_id(1)
    assert guardado.servicios == ("WIFI", "PISCINA")
    assert len(guardado.imagenes) == 1


def test_caso3_estructura_exacta_de_la_respuesta(cliente: TestClient) -> None:
    respuesta = registrar(cliente).json()

    assert set(respuesta) == {"success", "message", "timestamp", "errorCode", "data"}
    tipos = {
        "id_alojamiento": int,
        "nombre": str,
        "id_municipio": int,
        "total_habitaciones": int,
        "tipos_habitacion": list,
        "estado": str,
    }
    assert set(respuesta["data"]) == set(tipos)
    for campo, tipo in tipos.items():
        assert isinstance(respuesta["data"][campo], tipo), campo
    assert isinstance(respuesta["message"], str)
    assert respuesta["success"] is True


# ── Caso 2: alojamiento duplicado ───────────────────────────────────────


def test_caso2_alojamiento_duplicado_responde_409(cliente: TestClient) -> None:
    assert registrar(cliente).status_code == 201
    respuesta = registrar(cliente, nombre="hotel aliado central")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Ya existe un alojamiento con el mismo nombre en el municipio", "CONFLICT"
    )
    assert registrar(cliente, id_municipio=63690).status_code == 201


# ── Caso 4: sin habitaciones y demás 400 ────────────────────────────────


def test_caso4_alojamiento_sin_habitaciones_responde_400(cliente: TestClient) -> None:
    respuesta = registrar(cliente, habitaciones=[])

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El alojamiento debe tener al menos un tipo de habitación con cantidad mayor a 0",
        "BAD_REQUEST",
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"nombre": ""}, "El nombre del alojamiento es obligatorio"),
        ({"direccion": None}, "La dirección es obligatoria"),
        ({"id_municipio": None}, "El identificador del municipio es obligatorio"),
        (
            {"habitaciones": [{"tipo_habitacion": "SUITE", "cantidad": 1, "capacidad_personas": 2, "precio_noche": 1}]},
            "El tipo de habitación SUITE no es un valor activo de la categoría TIPO_HABITACION",
        ),
        (
            {"habitaciones": [{"tipo_habitacion": "DOBLE", "cantidad": 0, "capacidad_personas": 2, "precio_noche": 1}]},
            "La cantidad de habitaciones debe ser un entero mayor a 0",
        ),
        (
            {"habitaciones": [{"tipo_habitacion": "DOBLE", "cantidad": 3, "capacidad_personas": 0, "precio_noche": 1}]},
            "La capacidad de personas debe ser un entero mayor a 0",
        ),
        ({"imagenes": ["no-es-url"]}, "Cada imagen debe ser una URL http o https válida"),
    ],
)
def test_reglas_de_negocio_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "BAD_REQUEST")


def test_campos_obligatorios_omitidos_responden_400(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados(), json={})
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El nombre del alojamiento es obligatorio"


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        (
            {"habitaciones": [{"tipo_habitacion": "DOBLE", "cantidad": "veinte", "capacidad_personas": 2, "precio_noche": 1}]},
            "La cantidad de habitaciones debe ser un entero mayor a 0",
        ),
        (
            {"habitaciones": [{"tipo_habitacion": "DOBLE", "cantidad": 2, "capacidad_personas": 2.5, "precio_noche": 1}]},
            "La capacidad de personas debe ser un entero mayor a 0",
        ),
        (
            {"habitaciones": [{"tipo_habitacion": "DOBLE", "cantidad": 2, "capacidad_personas": 2, "precio_noche": "cien"}]},
            "El precio por noche debe ser un número mayor a 0",
        ),
        ({"habitaciones": "SENCILLA"}, "Las habitaciones deben ser una lista de objetos con tipo_habitacion, cantidad, capacidad_personas y precio_noche"),
        ({"id_municipio": "63001"}, "El identificador del municipio debe ser un entero positivo"),
        ({"latitud": "4.5"}, "La latitud debe ser un número entre -90 y 90"),
        ({"servicios": [1, 2]}, "Los servicios deben ser una lista de códigos de texto"),
        ({"nombre": 123}, "El nombre del alojamiento debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── Municipio inexistente o deshabilitado (404) ─────────────────────────


@pytest.mark.parametrize("id_municipio", [9999, 63130])
def test_municipio_inexistente_o_deshabilitado_responde_404(cliente: TestClient, id_municipio) -> None:
    respuesta = registrar(cliente, id_municipio=id_municipio)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un municipio habilitado con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryAlojamientoRepository):
        def crear(self, alojamiento):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_alojamientos] = RepositorioCaido
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el alojamiento", "SERVICE_UNAVAILABLE"
    )


# ── Edición (PUT) ───────────────────────────────────────────────────────


def test_editar_alojamiento_responde_200(cliente: TestClient) -> None:
    id_alojamiento = registrar(cliente).json()["data"]["id_alojamiento"]
    respuesta = editar(
        cliente,
        id_alojamiento,
        nombre="Hotel Aliado Plaza",
        habitaciones=[{"tipo_habitacion": "FAMILIAR", "cantidad": 4, "capacidad_personas": 5, "precio_noche": 300000}],
    )

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Alojamiento actualizado exitosamente",
        "errorCode": None,
        "data": {
            "id_alojamiento": id_alojamiento,
            "nombre": "Hotel Aliado Plaza",
            "id_municipio": 63001,
            "total_habitaciones": 4,
            "tipos_habitacion": ["FAMILIAR"],
            "estado": "ACTIVO",
        },
    }


def test_editar_errores(cliente: TestClient) -> None:
    id_alojamiento = registrar(cliente).json()["data"]["id_alojamiento"]
    otro = registrar(cliente, nombre="Hotel Dos").json()["data"]["id_alojamiento"]

    respuesta = editar(cliente, "abc")
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador del alojamiento no es válido", "BAD_REQUEST"
    )
    respuesta = editar(cliente, 9999)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        404, "No existe un alojamiento con el identificador indicado",
    )
    assert editar(cliente, otro).status_code == 409  # nombre de otro hotel
    assert editar(cliente, id_alojamiento, habitaciones=[]).status_code == 400
    assert editar(cliente, id_alojamiento, id_municipio=63130).status_code == 404


def test_editar_con_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    id_alojamiento = registrar(cliente).json()["data"]["id_alojamiento"]

    class RepositorioCaido(InMemoryAlojamientoRepository):
        def obtener_por_id(self, id_alojamiento):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_alojamientos] = RepositorioCaido
    respuesta = editar(cliente, id_alojamiento)

    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible actualizar el alojamiento"


# ── Seguridad: 401 y 403 ────────────────────────────────────────────────


def test_sin_token_o_token_invalido_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO_VALIDO).status_code == 401
    assert cliente.put(f"{RUTA}/1", json=CUERPO_VALIDO).status_code == 401
    assert cliente.post(
        RUTA, headers={"Authorization": "Bearer invalido"}, json=CUERPO_VALIDO
    ).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    for respuesta in (
        cliente.post(RUTA, headers=encabezados(rol), json=CUERPO_VALIDO),
        cliente.put(f"{RUTA}/1", headers=encabezados(rol), json=CUERPO_VALIDO),
    ):
        assert respuesta.status_code == 403
        assert respuesta.json()["errorCode"] == "FORBIDDEN"


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_crear_y_editar(cliente: TestClient) -> None:
    rutas = cliente.get("/openapi.json").json()["paths"]
    crear = rutas[RUTA]["post"]
    editar_op = rutas[f"{RUTA}/{{id_alojamiento}}"]["put"]

    assert set(crear["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    assert set(editar_op["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    ejemplo_201 = crear["responses"]["201"]["content"]["application/json"]["example"]
    assert ejemplo_201["message"] == "Alojamiento registrado exitosamente"
    assert ejemplo_201["data"]["total_habitaciones"] == 40
    ejemplo_400 = crear["responses"]["400"]["content"]["application/json"]["example"]
    assert ejemplo_400["message"] == (
        "El alojamiento debe tener al menos un tipo de habitación con cantidad mayor a 0"
    )
    assert ejemplo_400["errorCode"] == "BAD_REQUEST"
    assert "requestBody" in crear and "requestBody" in editar_op
