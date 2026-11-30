import copy

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.destinos import (
    obtener_repositorio_destinos,
    obtener_repositorio_territorios,
)
from app.domain.entities.departamento import Departamento
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.entities.pais import Pais
from app.main import app
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/geo/destinos"

CUERPO_VALIDO = {
    "nombre": "Reserva Natural Demo",
    "descripcion": "Reserva natural con senderos ecológicos y miradores.",
    "id_municipio": 63690,
    "tipos_turismo": ["AVENTURA", "ECOTURISMO"],
    "actividades": ["Senderismo", "Observación de aves"],
    "imagen_principal_url": "https://almacenamiento.ejemplo.com/destinos/15.jpg",
    "estado_destino": "ABIERTO",
    "avisos": [
        {
            "tipo": "RESTRICCION",
            "mensaje": "Acceso limitado a 50 personas por día.",
            "vigente_desde": "2026-10-01",
            "vigente_hasta": "2026-12-31",
        }
    ],
}


def territorios_de_prueba() -> InMemoryTerritorioRepository:
    """Salento y Armenia habilitados; Calarcá deshabilitado."""
    repo = InMemoryTerritorioRepository()
    repo.crear_pais_si_no_existe(Pais(1, "Colombia"))
    repo.crear_departamento_si_no_existe(Departamento(63, 1, "Quindío"))
    for municipio in (
        MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63),
        MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63),
        MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False),
    ):
        repo.crear_municipio_si_no_existe(municipio)
    return repo


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(101, rol)}"}


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    # Repositorio vacío: el destino de demostración 15 ya usa el nombre
    # "Reserva Natural Demo", y el Caso 1 parte de que el nombre está libre.
    return InMemoryDestinoRepository()


@pytest.fixture
def cliente(destinos):
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        # Después del arranque, para que la siembra no use estos repositorios.
        app.dependency_overrides[obtener_repositorio_destinos] = proveer(destinos)
        app.dependency_overrides[obtener_repositorio_territorios] = proveer(territorios_de_prueba())
        yield test_client
    app.dependency_overrides.clear()


def cuerpo(**cambios) -> dict:
    return {**copy.deepcopy(CUERPO_VALIDO), **cambios}


def registrar(cliente: TestClient, rol: str = "Administrador", **cambios):
    return cliente.post(RUTA, headers=encabezados(rol), json=cuerpo(**cambios))


def editar(cliente: TestClient, id_destino, **cambios):
    return cliente.put(f"{RUTA}/{id_destino}", headers=encabezados(), json=cuerpo(**cambios))


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


DATA_ESPERADA = {
    "id_destino": 1,
    "nombre": "Reserva Natural Demo",
    "id_municipio": 63690,
    "tipos_turismo": ["AVENTURA", "ECOTURISMO"],
    "estado_destino": "ABIERTO",
    "estado_coordenadas": "PENDIENTES",
    "estado": "ACTIVO",
}


# ── Caso 1 y Caso 3: registro exitoso y estructura ──────────────────────


def test_caso1_registro_exitoso(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Destino registrado exitosamente",
        "errorCode": None,
        "data": DATA_ESPERADA,
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo_respuesta = registrar(cliente).json()

    assert set(cuerpo_respuesta) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo_respuesta["data"]
    assert set(data) == set(DATA_ESPERADA)
    assert isinstance(data["id_destino"], int) and isinstance(data["id_municipio"], int)
    assert isinstance(data["tipos_turismo"], list)
    for campo in ("nombre", "estado_destino", "estado_coordenadas", "estado"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo_respuesta["message"], str)
    assert cuerpo_respuesta["success"] is True


def test_solo_campos_obligatorios(cliente: TestClient) -> None:
    respuesta = cliente.post(
        RUTA,
        headers=encabezados(),
        json={"nombre": "Mirador", "id_municipio": 63690, "tipos_turismo": ["CULTURAL"]},
    )
    assert respuesta.status_code == 201
    assert respuesta.json()["data"]["estado_destino"] == "ABIERTO"


def test_el_destino_registrado_se_ve_en_la_ficha_y_en_los_avisos() -> None:
    """Con los repositorios reales: la ficha (HU-16) no usa Depends."""
    app.dependency_overrides.clear()
    obtener_repositorio_destinos.cache_clear()
    obtener_repositorio_territorios.cache_clear()
    try:
        with TestClient(app) as test_client:
            # El destino 15 sembrado ya se llama "Reserva Natural Demo".
            respuesta = registrar(test_client, nombre="Cascada Escondida")
            assert respuesta.status_code == 201
            id_destino = respuesta.json()["data"]["id_destino"]
            assert id_destino == 24  # después de los sembrados 15, 16, 20, 22 y 23

            ficha = test_client.get(f"{RUTA}/{id_destino}", headers=encabezados("Cliente")).json()
            assert ficha["data"]["nombre"] == "Cascada Escondida"
            assert ficha["data"]["actividades"] == [
                {"id": 1, "nombre": "Senderismo"}, {"id": 2, "nombre": "Observación de aves"},
            ]
            assert ficha["data"]["coordenadas"] is None  # pendientes hasta HU-12

            avisos = test_client.get(f"{RUTA}/{id_destino}/avisos", headers=encabezados("Cliente"))
            assert avisos.status_code == 200
            assert avisos.json()["data"]["estado_destino"] == "ABIERTO"
    finally:
        obtener_repositorio_destinos.cache_clear()
        obtener_repositorio_territorios.cache_clear()


# ── Caso 2: destino duplicado ───────────────────────────────────────────


def test_caso2_destino_duplicado_responde_409(cliente: TestClient) -> None:
    registrar(cliente)
    respuesta = registrar(cliente)

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Ya existe un destino con el mismo nombre en el municipio", "CONFLICT"
    )


# ── Caso 4: sin tipo de turismo y demás 400 ─────────────────────────────


def test_caso4_sin_tipo_de_turismo_responde_400(cliente: TestClient) -> None:
    respuesta = registrar(cliente, tipos_turismo=[])

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Debe indicar al menos un tipo de turismo", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"nombre": None}, "El nombre del destino es obligatorio"),
        ({"id_municipio": None}, "El identificador del municipio es obligatorio"),
        ({"tipos_turismo": ["PLAYA"]}, "El tipo de turismo PLAYA no es un valor activo de la categoría TIPO_TURISMO"),
        ({"estado_destino": "PELIGROSO"}, "El estado del destino debe ser ABIERTO, RESTRINGIDO o CERRADO"),
        (
            {"avisos": [{"tipo": "ALERTA", "mensaje": "x", "vigente_desde": "2026-12-31", "vigente_hasta": "2026-01-01"}]},
            "La fecha vigente_hasta del aviso no puede ser anterior a vigente_desde",
        ),
    ],
)
def test_reglas_de_negocio_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == mensaje


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_municipio": "63690"}, "El identificador del municipio debe ser un entero positivo"),
        ({"tipos_turismo": "AVENTURA"}, "Los tipos de turismo deben ser una lista de códigos de texto"),
        ({"nombre": 123}, "El nombre del destino debe ser texto"),
        ({"avisos": [{"tipo": "ALERTA", "mensaje": 5}]}, "El mensaje del aviso debe ser texto"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


def test_cuerpo_que_no_es_json_responde_400(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers={**encabezados(), "Content-Type": "application/json"}, content="{")
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El cuerpo de la solicitud no es un JSON válido"


@pytest.mark.parametrize("id_municipio", [99999, 63130])
def test_municipio_inexistente_o_deshabilitado_responde_404(cliente: TestClient, id_municipio) -> None:
    respuesta = registrar(cliente, id_municipio=id_municipio)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un municipio habilitado con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryDestinoRepository):
        def crear(self, destino):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_destinos] = proveer(RepositorioCaido())
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el destino", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=cuerpo()).status_code == 401
    assert cliente.put(f"{RUTA}/1", json=cuerpo()).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert registrar(cliente, rol=rol).status_code == 403
    respuesta = cliente.put(f"{RUTA}/1", headers=encabezados(rol), json=cuerpo())
    assert respuesta.status_code == 403


# ── Edición (PUT) ───────────────────────────────────────────────────────


def test_edicion_exitosa(cliente: TestClient) -> None:
    id_destino = registrar(cliente).json()["data"]["id_destino"]

    respuesta = editar(cliente, id_destino, nombre="Reserva Renovada", estado_destino="CERRADO")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Destino actualizado exitosamente",
        "errorCode": None,
        "data": {**DATA_ESPERADA, "nombre": "Reserva Renovada", "estado_destino": "CERRADO"},
    }


def test_edicion_aplica_las_mismas_validaciones(cliente: TestClient) -> None:
    id_destino = registrar(cliente).json()["data"]["id_destino"]
    assert editar(cliente, id_destino, tipos_turismo=[]).json()["message"] == (
        "Debe indicar al menos un tipo de turismo"
    )
    assert editar(cliente, id_destino, id_municipio=63130).status_code == 404


def test_edicion_al_nombre_de_otro_destino_responde_409(cliente: TestClient) -> None:
    registrar(cliente)
    otro = registrar(cliente, nombre="Mirador").json()["data"]["id_destino"]
    assert editar(cliente, otro).status_code == 409


def test_edicion_con_identificador_invalido_responde_400(cliente: TestClient) -> None:
    respuesta = editar(cliente, "abc")
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El identificador del destino no es válido", "BAD_REQUEST"
    )


def test_edicion_de_destino_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = editar(cliente, 9999)
    assert respuesta.status_code == 404
    assert respuesta.json()["message"] == "No existe un destino con el identificador indicado"


def test_edicion_con_tipo_invalido_responde_400_en_espanol(cliente: TestClient) -> None:
    respuesta = editar(cliente, 1, id_municipio="x")
    assert respuesta.status_code == 400
    assert respuesta.json()["message"] == "El identificador del municipio debe ser un entero positivo"


def test_edicion_con_falla_de_base_de_datos_responde_503(cliente: TestClient, destinos) -> None:
    id_destino = registrar(cliente).json()["data"]["id_destino"]

    def caer(*_):
        raise ConnectionError("BD no disponible")
    destinos.actualizar = caer

    respuesta = editar(cliente, id_destino)
    assert respuesta.status_code == 503
    assert respuesta.json()["message"] == "No fue posible actualizar el destino"


def test_la_ruta_de_coordenadas_conserva_sus_mensajes(cliente: TestClient) -> None:
    respuesta = cliente.put(f"{RUTA}/15/coordenadas", headers=encabezados(), json={"latitud": "x"})
    assert respuesta.json()["message"] == "La latitud debe estar entre -90 y 90"


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_post_y_put(cliente: TestClient) -> None:
    esquema = cliente.get("/openapi.json").json()

    post = esquema["paths"][RUTA]["post"]
    assert set(post["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    put = esquema["paths"][f"{RUTA}/{{id_destino}}"]["put"]
    assert set(put["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
    ejemplo = post["responses"]["201"]["content"]["application/json"]["example"]
    assert ejemplo["message"] == "Destino registrado exitosamente"
    assert ejemplo["data"]["estado_coordenadas"] == "PENDIENTES"
    conflicto = post["responses"]["409"]["content"]["application/json"]["example"]
    assert conflicto["message"] == "Ya existe un destino con el mismo nombre en el municipio"
    assert conflicto["data"] is None
