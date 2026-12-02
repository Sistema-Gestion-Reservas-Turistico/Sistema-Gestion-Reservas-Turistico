import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import obtener_repositorio_restaurantes
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.main import app
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/alimentacion/menu"
ADMIN = 2
CUERPO = {
    "id_restaurante": 12,
    "tipo_item": "PLATILLO",
    "nombre": "Bandeja paisa",
    "precio": 32000,
    "contiene_alergenos": True,
    "alergenos": ["LACTEOS"],
}


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(ADMIN, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def restaurantes() -> InMemoryRestauranteRepository:
    """Precondición: el 12 está activo con dos ítems (posiciones 1 y 2); el 13 está inactivo."""
    repositorio = InMemoryRestauranteRepository()
    repositorio.crear_si_no_existe(Restaurante(12, "Restaurante Aliado Central", menu=(
        ItemMenu("Calentado con arepa", "DESAYUNO", id_item=1022, precio=15000, orden=1),
        ItemMenu("Ensalada de quinua", "ALMUERZO", id_item=1023, precio=18000, orden=2),
    )))
    repositorio.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
    return repositorio


@pytest.fixture
def cliente(restaurantes):
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(restaurantes)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, cuerpo=CUERPO, **kwargs):
    return cliente.post(RUTA, json=cuerpo, headers=encabezados(**kwargs))


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_registro_exitoso_de_un_platillo(cliente: TestClient) -> None:
    respuesta = registrar(cliente, {**CUERPO, "orden": 3})

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Ítem de carta registrado exitosamente",
        "errorCode": None,
        "data": {
            "id_item": 1024,
            "id_restaurante": 12,
            "tipo_item": "PLATILLO",
            "nombre": "Bandeja paisa",
            "precio": 32000,
            "contiene_alergenos": True,
            "alergenos": ["LACTEOS"],
            "etiquetas_dieta": [],
            "orden": 3,
            "estado": "DISPONIBLE",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente, {**CUERPO, "precio": 32000.5}).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_item", "id_restaurante", "tipo_item", "nombre", "precio", "contiene_alergenos",
        "alergenos", "etiquetas_dieta", "orden", "estado",
    }
    for campo in ("id_item", "id_restaurante", "orden"):
        assert isinstance(data[campo], int), campo
    for campo in ("tipo_item", "nombre", "estado"):
        assert isinstance(data[campo], str), campo
    assert data["precio"] == 32000.5
    assert isinstance(data["contiene_alergenos"], bool)
    assert all(isinstance(v, str) for v in data["alergenos"] + data["etiquetas_dieta"])
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_el_item_aparece_en_la_carta_en_su_posicion(cliente: TestClient) -> None:
    registrar(cliente, {**CUERPO, "orden": 2, "etiquetas_dieta": ["VEGETARIANA"]})
    carta = cliente.get(RUTA, params={"id_restaurante": 12}, headers=encabezados()).json()["data"]["items"]
    assert [i["nombre"] for i in carta] == ["Calentado con arepa", "Bandeja paisa", "Ensalada de quinua"]
    assert carta[1]["etiquetas_dieta"] == [{"codigo": "VEGETARIANA", "nombre": "Vegetariana"}]


def test_combo_con_items_del_restaurante(cliente: TestClient) -> None:
    respuesta = registrar(cliente, {**CUERPO, "tipo_item": "COMBO", "nombre": "Combo paisa", "componentes": [1022, 1023]})
    assert (respuesta.status_code, respuesta.json()["data"]["tipo_item"]) == (201, "COMBO")


# ── Caso 2 ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_restaurante", [9999, 13])
def test_caso2_restaurante_inexistente_o_inactivo(cliente: TestClient, id_restaurante) -> None:
    respuesta = registrar(cliente, {**CUERPO, "id_restaurante": id_restaurante})

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un restaurante aliado activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 4 y demás validaciones ─────────────────────────────────────────


def test_caso4_alergenos_sin_declarar(cliente: TestClient) -> None:
    cuerpo = {k: v for k, v in CUERPO.items() if k != "contiene_alergenos"}
    respuesta = registrar(cliente, cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("Debe indicar si el ítem contiene alérgenos comunes", "BAD_REQUEST")


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"precio": 0}, "El precio debe ser mayor a 0"),
        ({"precio": "abc"}, "El precio debe ser un número mayor a 0"),
        ({"tipo_item": "POSTRE"}, "El tipo de ítem debe ser PLATILLO, BEBIDA o COMBO"),
        ({"alergenos": []}, "Si el ítem contiene alérgenos debe indicar al menos uno en alergenos"),
        ({"contiene_alergenos": "si"}, "El campo contiene_alergenos debe ser verdadero o falso"),
        ({"id_restaurante": "12"}, "El identificador del restaurante debe ser un entero positivo"),
        ({"tipo_item": "COMBO", "componentes": [1022]}, "Un combo debe incluir al menos dos ítems existentes del restaurante en componentes"),
        ({"etiquetas_dieta": ["KETO"]}, "La etiqueta de dieta KETO no existe en el catálogo de parámetros"),
    ],
)
def test_validaciones_responden_400(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, {**CUERPO, **cambios})
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


def test_sin_cuerpo_responde_400(cliente: TestClient) -> None:
    respuesta = cliente.post(RUTA, headers=encabezados())
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "Debe indicar el restaurante")


def test_duplicado_responde_409(cliente: TestClient) -> None:
    assert registrar(cliente).status_code == 201
    respuesta = registrar(cliente, {**CUERPO, "nombre": " bandeja PAISA "})

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Ya existe un ítem con el mismo nombre y tipo en el restaurante", "CONFLICT"
    )


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRestauranteRepository):
        def agregar_item(self, id_restaurante, item):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(RepositorioCaido())
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar el ítem en la carta", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Guía", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert registrar(cliente, rol=rol).status_code == 403


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_bandeja_paisa_ya_existe_y_un_item_nuevo_se_registra() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_restaurantes.cache_clear()
    with TestClient(app) as c:
        token = c.post(
            "/api/v1/auth/login", json={"correo": "admin.demo@correo.com", "password": "Viaje2026"}
        ).json()["data"]["token"]
        auth = {"Authorization": f"Bearer {token}"}
        duplicado = c.post(RUTA, json=CUERPO, headers=auth)
        nuevo = c.post(RUTA, json={**CUERPO, "nombre": "Sancocho trifásico", "orden": 3}, headers=auth)
    obtener_repositorio_restaurantes.cache_clear()

    assert duplicado.status_code == 409
    assert (nuevo.status_code, nuevo.json()["data"]["id_item"], nuevo.json()["data"]["orden"]) == (201, 1403, 3)


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["post"]

    assert set(operacion["responses"]) == {"201", "400", "401", "403", "404", "409", "503"}
    exito = operacion["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["nombre"], exito["data"]["alergenos"]) == ("Bandeja paisa", ["LACTEOS"])
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "Debe indicar si el ítem contiene alérgenos comunes"
