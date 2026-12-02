from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.alimentacion import obtener_repositorio_restaurantes
from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.main import app
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.security.jwt_tokens import crear_token_jwt


ADMIN = 2


def ruta(id_item) -> str:
    return f"/api/v1/alimentacion/menu/{id_item}/disponibilidad"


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
def cliente():
    """Precondición: el ítem 1024 existe y está DISPONIBLE; el 1032 está PAUSADO."""
    restaurantes = InMemoryRestauranteRepository()
    restaurantes.crear_si_no_existe(Restaurante(12, "Restaurante Aliado Central", menu=(
        ItemMenu("Bandeja paisa", "ALMUERZO", id_item=1024, precio=32000),
        ItemMenu("Bowl de vegetales", "ALMUERZO", estado="PAUSADO", id_item=1032, precio=21000),
    )))
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(restaurantes)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def actualizar(cliente: TestClient, id_item=1024, cuerpo=None, **kwargs):
    cuerpo = {"disponible": False, "motivo": "Insumo agotado"} if cuerpo is None else cuerpo
    return cliente.patch(ruta(id_item), json=cuerpo, headers=encabezados(**kwargs))


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_pausa_exitosa_de_un_platillo(cliente: TestClient) -> None:
    respuesta = actualizar(cliente)

    assert respuesta.status_code == 200
    cuerpo = sin_timestamp(respuesta.json())
    fecha = cuerpo["data"].pop("fecha_actualizacion")
    assert datetime.fromisoformat(fecha).utcoffset().total_seconds() == -5 * 3600
    assert cuerpo == {
        "success": True,
        "message": "Disponibilidad del ítem actualizada exitosamente",
        "errorCode": None,
        "data": {
            "id_item": 1024,
            "nombre": "Bandeja paisa",
            "disponible": False,
            "estado": "PAUSADO",
            "motivo": "Insumo agotado",
        },
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = actualizar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_item", "nombre", "disponible", "estado", "motivo", "fecha_actualizacion"}
    assert isinstance(data["id_item"], int)
    assert isinstance(data["disponible"], bool)
    for campo in ("nombre", "estado", "motivo", "fecha_actualizacion"):
        assert isinstance(data[campo], str), campo
    datetime.fromisoformat(data["fecha_actualizacion"])
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


def test_reactivar_y_ver_en_la_carta(cliente: TestClient) -> None:
    data = actualizar(cliente, 1032, {"disponible": True}).json()["data"]
    assert (data["estado"], data["disponible"], data["motivo"]) == ("DISPONIBLE", True, None)

    actualizar(cliente)  # pausa la 1024
    carta = cliente.get("/api/v1/alimentacion/menu", params={"id_restaurante": 12}, headers=encabezados()).json()
    assert [i["id_item"] for i in carta["data"]["items"]] == [1032]


def test_mismo_estado_responde_200_sin_cambios(cliente: TestClient) -> None:
    primera = actualizar(cliente).json()["data"]
    respuesta = actualizar(cliente, cuerpo={"disponible": False, "motivo": "Otro"})

    assert respuesta.status_code == 200
    assert respuesta.json()["message"] == "El ítem ya tenía la disponibilidad solicitada; no se realizaron cambios"
    assert respuesta.json()["data"] == primera


# ── Caso 2 ──────────────────────────────────────────────────────────────


def test_caso2_item_inexistente(cliente: TestClient) -> None:
    respuesta = actualizar(cliente, 9999, {"disponible": False})

    assert respuesta.status_code == 404
    assert sin_timestamp(respuesta.json()) == error("No existe un ítem de carta con el identificador indicado", "NOT_FOUND")


# ── Caso 4 ──────────────────────────────────────────────────────────────


# Tipo inválido: lo rechaza el esquema (VALIDATION_ERROR); omitido: el caso de uso (BAD_REQUEST).
@pytest.mark.parametrize(
    ("cuerpo", "codigo"),
    [
        ({"disponible": "no"}, "VALIDATION_ERROR"),
        ({"disponible": 0}, "VALIDATION_ERROR"),
        ({}, "BAD_REQUEST"),
        ({"motivo": "x"}, "BAD_REQUEST"),
        ({"disponible": None}, "BAD_REQUEST"),
    ],
)
def test_caso4_disponible_invalido_u_omitido(cliente: TestClient, cuerpo, codigo) -> None:
    respuesta = actualizar(cliente, cuerpo=cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "El campo disponible es obligatorio y debe ser verdadero o falso", codigo
    )


def test_sin_cuerpo_responde_400(cliente: TestClient) -> None:
    respuesta = cliente.patch(ruta(1024), headers=encabezados())
    assert (respuesta.status_code, respuesta.json()["message"]) == (
        400, "El campo disponible es obligatorio y debe ser verdadero o falso",
    )


def test_identificador_invalido(cliente: TestClient) -> None:
    respuesta = actualizar(cliente, "abc")
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El identificador del ítem no es válido")


def test_motivo_no_texto(cliente: TestClient) -> None:
    respuesta = actualizar(cliente, cuerpo={"disponible": False, "motivo": 5})
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, "El motivo debe ser texto")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryRestauranteRepository):
        def actualizar_disponibilidad(self, id_item, estado, motivo, ahora):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_restaurantes] = proveer(RepositorioCaido())
    respuesta = actualizar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible actualizar la disponibilidad del ítem", "SERVICE_UNAVAILABLE"
    )


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.patch(ruta(1024), json={"disponible": False}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Guía", "Conductor"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert actualizar(cliente, rol=rol).status_code == 403


# ── Con los datos de demostración: pedidos nuevos ───────────────────────


def test_demo_pausar_la_bandeja_impide_pedirla() -> None:
    app.dependency_overrides.clear()
    obtener_repositorio_restaurantes.cache_clear()
    with TestClient(app) as c:
        def token(correo: str) -> dict:
            t = c.post("/api/v1/auth/login", json={"correo": correo, "password": "Viaje2026"}).json()["data"]["token"]
            return {"Authorization": f"Bearer {t}"}

        pausa = c.patch(ruta(1024), json={"disponible": False, "motivo": "Insumo agotado"}, headers=token("admin.demo@correo.com"))
        pedido = c.post(
            "/api/v1/alimentacion/pedidos",
            json={"id_restaurante": 12, "items": [{"id_item": 1024, "cantidad": 1}]},
            headers=token("cliente.activo@correo.com"),
        )
    obtener_repositorio_restaurantes.cache_clear()

    assert (pausa.status_code, pausa.json()["data"]["estado"]) == (200, "PAUSADO")
    assert pedido.status_code == 409


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_el_endpoint(cliente: TestClient) -> None:
    operacion = cliente.get("/openapi.json").json()["paths"][ruta("{id_item}")]["patch"]

    assert set(operacion["responses"]) == {"200", "400", "401", "403", "404", "503"}
    exito = operacion["responses"]["200"]["content"]["application/json"]["example"]
    assert (exito["data"]["estado"], exito["data"]["motivo"]) == ("PAUSADO", "Insumo agotado")
    error_400 = operacion["responses"]["400"]["content"]["application/json"]["example"]
    assert error_400["message"] == "El campo disponible es obligatorio y debe ser verdadero o falso"
    cuerpo = operacion["requestBody"]["content"]["application/json"]["schema"]
    assert "anyOf" in cuerpo or "$ref" in cuerpo
