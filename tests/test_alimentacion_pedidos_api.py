import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import (
    obtener_repositorio_menus_especiales,
    obtener_repositorio_pedidos,
    obtener_repositorio_restaurantes,
)
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.main import app
from app.repositories.adapters.in_memory_menu_especial_repository import InMemoryMenuEspecialRepository
from app.repositories.adapters.in_memory_pedido_repository import InMemoryPedidoRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/alimentacion/pedidos"
CUERPO = {"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": 2}]}


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = 1, rol: str = "Cliente") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: restaurante 12 activo; 1024 DISPONIBLE a 32.000 y 1031 PAUSADO."""
    restaurantes = InMemoryRestauranteRepository()
    restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
        ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000),
        ItemMenu("Ensalada de quinua", "ALMUERZO", estado="PAUSADO", id_item=1031, precio=18000),
    )))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(restaurantes)
    app.dependency_overrides[obtener_repositorio_menus_especiales] = proveer(InMemoryMenuEspecialRepository())
    app.dependency_overrides[obtener_repositorio_pedidos] = proveer(InMemoryPedidoRepository())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, cuerpo=None, id_usuario=1):
    return cliente.post(RUTA, headers=encabezados(id_usuario), json=CUERPO if cuerpo is None else cuerpo)


def confirmar(cliente: TestClient, id_pedido=1, id_usuario=1):
    return cliente.patch(f"{RUTA}/{id_pedido}/confirmacion", headers=encabezados(id_usuario))


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_creacion_de_un_pedido_en_borrador(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Pedido creado exitosamente en estado borrador",
        "errorCode": None,
        "data": {
            "id_pedido": 1,
            "id_restaurante": 12,
            "estado": "BORRADOR",
            "items": [{"id_item": 1024, "nombre": "Bandeja paisa", "cantidad": 2, "precio_unitario": 32000}],
            "total": 64000,
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_pedido", "id_restaurante", "estado", "items", "total"}
    for campo in ("id_pedido", "id_restaurante", "total"):
        assert isinstance(data[campo], int), campo
    assert isinstance(data["estado"], str) and isinstance(data["items"], list)
    for item in data["items"]:
        assert set(item) == {"id_item", "nombre", "cantidad", "precio_unitario"}
        assert isinstance(item["nombre"], str)
        assert all(isinstance(item[c], int) for c in ("id_item", "cantidad", "precio_unitario"))
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: ítem no disponible ──────────────────────────────────────────


def test_caso2_item_pausado(cliente: TestClient) -> None:
    respuesta = registrar(cliente, {"id_restaurante": 12, "items": [{"id_item": 1031, "cantidad": 1}]})

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Uno de los ítems seleccionados no está disponible: el ítem 1031 está PAUSADO", "CONFLICT"
    )


# ── Caso 4 y demás 400 / 404 ────────────────────────────────────────────


def test_caso4_pedido_sin_items(cliente: TestClient) -> None:
    respuesta = registrar(cliente, {"id_restaurante": 12, "items": []})

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El pedido debe incluir al menos un ítem con cantidad mayor a 0", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ({"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": 0}]}, "La cantidad del ítem 1024 debe ser un entero mayor a 0"),
        ({"id_restaurante": 12, "items": [{"id_item": 7777, "cantidad": 1}]}, "El ítem 7777 no pertenece al restaurante 12"),
        ({"items": [{"id_item": 1024, "cantidad": 1}]}, "Debe indicar el restaurante"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cuerpo, mensaje) -> None:
    respuesta = registrar(cliente, cuerpo)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


@pytest.mark.parametrize(
    ("cuerpo", "mensaje"),
    [
        ({"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": "2"}]}, "La cantidad de cada ítem debe ser un entero mayor a 0"),
        ({"id_restaurante": "12", "items": [{"id_item": 1024, "cantidad": 2}]}, "El identificador del restaurante debe ser un entero positivo"),
        ({"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": 2}], "id_reserva": "x"}, "El identificador de la reserva debe ser un entero positivo"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cuerpo, mensaje) -> None:
    respuesta = registrar(cliente, cuerpo)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


def test_restaurante_inexistente_responde_404(cliente: TestClient) -> None:
    respuesta = registrar(cliente, {"id_restaurante": 9999, "items": [{"id_item": 1024, "cantidad": 1}]})
    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe un restaurante aliado activo con el identificador indicado", "NOT_FOUND"
    )


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPedidoRepository):
        def registrar(self, pedido):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_pedidos] = proveer(RepositorioCaido())
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error("No fue posible registrar el pedido", "SERVICE_UNAVAILABLE")


# ── Confirmación ────────────────────────────────────────────────────────


def test_confirmacion_pasa_a_confirmado(cliente: TestClient) -> None:
    registrar(cliente)
    respuesta = confirmar(cliente)

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert (cuerpo["message"], cuerpo["data"]["estado"], cuerpo["data"]["total"]) == (
        "Pedido confirmado exitosamente", "CONFIRMADO", 64000,
    )


def test_confirmar_dos_veces_responde_409(cliente: TestClient) -> None:
    registrar(cliente)
    confirmar(cliente)
    respuesta = confirmar(cliente)
    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error("El pedido ya fue confirmado y no admite cambios", "CONFLICT")


@pytest.mark.parametrize(("id_pedido", "id_usuario"), [(99, 1), (1, 8)])
def test_confirmar_pedido_inexistente_o_ajeno_responde_404(cliente: TestClient, id_pedido, id_usuario) -> None:
    registrar(cliente)
    respuesta = confirmar(cliente, id_pedido, id_usuario)
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        404, "No existe un pedido del cliente con el identificador indicado",
    )


def test_confirmar_id_invalido_responde_400(cliente: TestClient) -> None:
    assert confirmar(cliente, "abc").status_code == 400


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO).status_code == 401
    assert cliente.patch(f"{RUTA}/1/confirmacion").status_code == 401


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_bandeja_paisa_y_bowl_pausado() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_pedidos.cache_clear()
    try:
        with TestClient(app) as c:
            creado = c.post(RUTA, headers=encabezados(), json={**CUERPO, "id_reserva": 9001})
            assert (creado.status_code, creado.json()["data"]["total"]) == (201, 64000)
            pausado = c.post(RUTA, headers=encabezados(), json={"id_restaurante": 12, "items": [{"id_item": 1032, "cantidad": 1}]})
            assert pausado.status_code == 409
    finally:
        obtener_repositorio_pedidos.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_los_endpoints(cliente: TestClient) -> None:
    paths = cliente.get("/openapi.json").json()["paths"]
    crear = paths[RUTA]["post"]
    assert set(crear["responses"]) == {"201", "400", "401", "404", "409", "503"}
    assert crear["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("RegistrarPedidoRequest")
    exito = crear["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["estado"], exito["data"]["total"]) == ("BORRADOR", 64000)
    assert crear["responses"]["400"]["content"]["application/json"]["example"]["message"] == (
        "El pedido debe incluir al menos un ítem con cantidad mayor a 0"
    )
    confirmacion = paths[f"{RUTA}/{{id_pedido}}/confirmacion"]["patch"]
    assert set(confirmacion["responses"]) == {"200", "400", "401", "404", "409", "503"}
