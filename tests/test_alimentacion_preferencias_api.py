import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import obtener_repositorio_pedidos, obtener_repositorio_restaurantes
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.entities.pedido import ItemPedido, Pedido
from app.main import app
from app.repositories.adapters.in_memory_pedido_repository import InMemoryPedidoRepository
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.security.jwt_tokens import crear_token_jwt


CUERPO = {"id_item": 1024, "ingredientes_excluidos": ["Chicharrón"], "ingredientes_agregados": ["Aguacate"]}


def ruta(id_pedido) -> str:
    return f"/api/v1/alimentacion/pedidos/{id_pedido}/preferencias"


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(id_usuario: int = 1) -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(id_usuario, 'Cliente')}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def pedidos() -> InMemoryPedidoRepository:
    return InMemoryPedidoRepository()


@pytest.fixture
def cliente(pedidos):
    """Precondición: el pedido 1 es del cliente 1, está en BORRADOR y la bandeja 1024 trae Chicharrón."""
    restaurantes = InMemoryRestauranteRepository()
    restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
        ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000, alergenos=("HUEVO",),
                 ingredientes=("Frijoles", "Chicharrón", "Huevo")),
    ), adicionales=("Aguacate",)))
    pedidos.registrar(Pedido(0, 1, 12, (ItemPedido(1024, "Bandeja paisa", 2, 32000),)))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(restaurantes)
    app.dependency_overrides[obtener_repositorio_pedidos] = proveer(pedidos)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, id_pedido=1, id_usuario=1, **cambios):
    return cliente.put(ruta(id_pedido), headers=encabezados(id_usuario), json={**CUERPO, **cambios})


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_registro_exitoso(cliente: TestClient) -> None:
    respuesta = registrar(cliente, alergias=["MANI"])

    assert respuesta.status_code == 200
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Preferencias del pedido registradas exitosamente",
        "errorCode": None,
        "data": {
            "id_pedido": 1,
            "id_item": 1024,
            "ingredientes_excluidos": ["Chicharrón"],
            "ingredientes_agregados": ["Aguacate"],
            "alergias": ["MANI"],
            "advertencias": [],
            "estado_pedido": "BORRADOR",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente, alergias=["HUEVO"]).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {
        "id_pedido", "id_item", "ingredientes_excluidos", "ingredientes_agregados",
        "alergias", "advertencias", "estado_pedido",
    }
    assert isinstance(data["id_pedido"], int) and isinstance(data["id_item"], int)
    for campo in ("ingredientes_excluidos", "ingredientes_agregados", "alergias", "advertencias"):
        assert isinstance(data[campo], list) and all(isinstance(v, str) for v in data[campo]), campo
    assert isinstance(data["estado_pedido"], str)
    assert data["advertencias"] == ["El platillo Bandeja paisa contiene HUEVO, declarado como alergia"]
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: pedido inexistente o ajeno ──────────────────────────────────


@pytest.mark.parametrize(("id_pedido", "id_usuario"), [(9999, 1), (1, 8)])
def test_caso2_pedido_inexistente_o_ajeno(cliente: TestClient, id_pedido, id_usuario) -> None:
    respuesta = registrar(cliente, id_pedido, id_usuario)

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error(
        "No existe el pedido indicado para el cliente autenticado", "NOT_FOUND"
    )


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_ingrediente_que_no_pertenece_al_platillo(cliente: TestClient) -> None:
    respuesta = registrar(cliente, ingredientes_excluidos=["Langosta"])

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El ingrediente a excluir no pertenece al platillo seleccionado: Langosta", "BAD_REQUEST"
    )


def test_adicional_no_definido(cliente: TestClient) -> None:
    respuesta = registrar(cliente, ingredientes_agregados=["Trufa"])
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        400, "El ingrediente a agregar no está definido como adicional en la carta: Trufa",
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"ingredientes_excluidos": "Chicharrón"}, "El campo ingredientes_excluidos debe ser una lista de textos"),
        ({"alergias": [1]}, "El campo alergias debe ser una lista de textos"),
        ({"id_item": "1024"}, "El id_item de cada ítem debe ser un entero positivo"),
    ],
)
def test_tipos_invalidos_responden_400_en_espanol(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(mensaje, "VALIDATION_ERROR")


# ── 409: pedido confirmado (NEW-06) ─────────────────────────────────────


def test_pedido_confirmado_responde_409(cliente: TestClient) -> None:
    assert cliente.patch("/api/v1/alimentacion/pedidos/1/confirmacion", headers=encabezados()).status_code == 200
    respuesta = registrar(cliente)
    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error("El pedido ya fue confirmado y no admite cambios", "CONFLICT")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPedidoRepository):
        def guardar_preferencias(self, id_pedido, item):
            raise ConnectionError("BD no disponible")

    caido = RepositorioCaido()
    caido.registrar(Pedido(0, 1, 12, (ItemPedido(1024, "Bandeja paisa", 2, 32000),)))
    app.dependency_overrides[obtener_repositorio_pedidos] = proveer(caido)
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar las preferencias del pedido", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.put(ruta(1), json=CUERPO).status_code == 401


# ── Con los datos de demostración: pedido de NEW-06 y su personalización ─


def test_demo_crear_personalizar_y_confirmar() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_pedidos.cache_clear()
    try:
        with TestClient(app) as c:
            creado = c.post(
                "/api/v1/alimentacion/pedidos",
                headers=encabezados(),
                json={"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": 2}]},
            ).json()["data"]
            preferencias = c.put(ruta(creado["id_pedido"]), headers=encabezados(), json={**CUERPO, "alergias": ["MANI"]})
            assert (preferencias.status_code, preferencias.json()["data"]["advertencias"]) == (200, [])
            c.patch(f"/api/v1/alimentacion/pedidos/{creado['id_pedido']}/confirmacion", headers=encabezados())
            assert c.put(ruta(creado["id_pedido"]), headers=encabezados(), json=CUERPO).status_code == 409
    finally:
        obtener_repositorio_pedidos.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_pedido}")]["put"]

    assert set(operacion["responses"]) == {"200", "400", "401", "404", "409", "503"}
    esquema = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert esquema["$ref"].endswith("RegistrarPreferenciasRequest")
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["ingredientes_excluidos"], exito["data"]["estado_pedido"]) == (["Chicharrón"], "BORRADOR")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"].startswith("El ingrediente a excluir no pertenece al platillo seleccionado")
