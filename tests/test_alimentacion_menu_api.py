import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import obtener_repositorio_restaurantes
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.main import app
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/alimentacion/menu"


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
    """Precondición: el 12 tiene un ítem VEGETARIANA disponible; el 14, ninguno."""
    restaurantes = InMemoryRestauranteRepository()
    restaurantes.crear_si_no_existe(Restaurante(12, "Aliado", menu=(
        ItemMenu("Ensalada de quinua", "ALMUERZO", id_item=1031, precio=18000, etiquetas_dieta=("VEGETARIANA",)),
        ItemMenu("Bowl vegano", "ALMUERZO", "PAUSADO", 1032, 21000, ("VEGETARIANA",)),
        ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1029, precio=32000, alergenos=("HUEVO",)),
    )))
    restaurantes.crear_si_no_existe(Restaurante(14, "Solo carnes", menu=(ItemMenu("Churrasco", "ALMUERZO", id_item=1401, precio=40000),)))
    restaurantes.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(restaurantes)
    # RESTRICCION_ALIMENTARIA son los parámetros sembrados al arrancar (HU-04).
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def consultar(cliente: TestClient, rol="Cliente", **parametros):
    return cliente.get(RUTA, params=parametros, headers=encabezados(rol))


# ── Caso 1 y Caso 3: filtro por etiqueta y estructura ───────────────────


def test_caso1_consulta_filtrada_por_etiqueta(cliente: TestClient) -> None:
    respuesta = consultar(cliente, id_restaurante=12, etiqueta="VEGETARIANA")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Consulta de carta con etiquetas de dieta exitosa",
        "errorCode": None,
        "data": {
            "id_restaurante": 12,
            "etiqueta_filtro": "VEGETARIANA",
            "total_items": 1,
            "items": [
                {
                    "id_item": 1031,
                    "nombre": "Ensalada de quinua",
                    "precio": 18000,
                    "etiquetas_dieta": [{"codigo": "VEGETARIANA", "nombre": "Vegetariana"}],
                    "alergenos": [],
                }
            ],
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = consultar(cliente, id_restaurante=12, etiqueta="VEGETARIANA").json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_restaurante", "etiqueta_filtro", "total_items", "items"}
    assert isinstance(data["id_restaurante"], int) and isinstance(data["total_items"], int)
    assert isinstance(data["etiqueta_filtro"], str)
    assert data["total_items"] == len(data["items"])
    for item in data["items"]:
        assert set(item) == {"id_item", "nombre", "precio", "etiquetas_dieta", "alergenos"}
        assert all(set(e) == {"codigo", "nombre"} for e in item["etiquetas_dieta"])
        assert "VEGETARIANA" in [e["codigo"] for e in item["etiquetas_dieta"]]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_sin_etiqueta_devuelve_la_carta_disponible(cliente: TestClient) -> None:
    data = consultar(cliente, id_restaurante=12).json()["data"]
    assert data["etiqueta_filtro"] is None
    assert [i["id_item"] for i in data["items"]] == [1029, 1031]  # sin el PAUSADO


# ── Caso 2: sin ítems con la etiqueta ───────────────────────────────────


def test_caso2_sin_items_con_la_etiqueta(cliente: TestClient) -> None:
    respuesta = consultar(cliente, id_restaurante=14, etiqueta="VEGETARIANA")

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": False,
        "message": "No existen platillos con la etiqueta indicada en el restaurante",
        "errorCode": "NO_RESULTS",
        "data": {"id_restaurante": 14, "etiqueta_filtro": "VEGETARIANA", "total_items": 0, "items": []},
    }


# ── Caso 4: etiqueta inexistente y demás errores ────────────────────────


def test_caso4_etiqueta_inexistente(cliente: TestClient) -> None:
    respuesta = consultar(cliente, id_restaurante=12, etiqueta="CARNIVORA")

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "La etiqueta de dieta indicada no existe en el catálogo de parámetros", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("parametros", "mensaje"),
    [
        ({}, "Debe indicar el restaurante"),
        ({"id_restaurante": "doce"}, "El identificador del restaurante debe ser un entero positivo"),
    ],
)
def test_restaurante_faltante_o_invalido_responde_400(cliente: TestClient, parametros, mensaje) -> None:
    respuesta = consultar(cliente, **parametros)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize("id_restaurante", [13, 999])
def test_restaurante_inexistente_o_inactivo_responde_404(cliente: TestClient, id_restaurante) -> None:
    respuesta = consultar(cliente, id_restaurante=id_restaurante)
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un restaurante activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5: falla de base de datos ──────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRestauranteRepository):
        def obtener_por_id(self, id_restaurante):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(RepositorioCaido())
    respuesta = consultar(cliente, id_restaurante=12)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible consultar la carta del restaurante", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.get(RUTA, params={"id_restaurante": 12}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Administrador", "Conductor", "Guía"])
def test_cualquier_rol_autenticado_puede_consultar(cliente: TestClient, rol) -> None:
    assert consultar(cliente, rol, id_restaurante=12).status_code == 200


# ── Con los datos sembrados ─────────────────────────────────────────────


def test_restaurante_demo_12() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_restaurantes.cache_clear()
    try:
        with TestClient(app) as c:
            data = c.get(RUTA, params={"id_restaurante": 12, "etiqueta": "VEGETARIANA"}, headers=encabezados()).json()["data"]
            assert [i["nombre"] for i in data["items"]] == ["Ensalada de quinua"]
    finally:
        obtener_repositorio_restaurantes.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][RUTA]["get"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "503"}
    nombres = {p["name"]: p for p in operacion["parameters"]}
    assert {"id_restaurante", "etiqueta"} <= set(nombres)
    ejemplos = operacion["responses"]["200"]["content"]["application/json"]["examples"]
    assert ejemplos["con_resultados"]["value"]["data"]["items"][0]["nombre"] == "Ensalada de quinua"
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "La etiqueta de dieta indicada no existe en el catálogo de parámetros"
