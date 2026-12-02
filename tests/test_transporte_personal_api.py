import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.conductores import obtener_repositorio_asignaciones_conductor
from app.api.dependencies.personal_operativo import obtener_repositorio_personal
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.main import app
from app.repositories.adapters.in_memory_asignacion_conductor_repository import InMemoryAsignacionConductorRepository
from app.repositories.adapters.in_memory_personal_operativo_repository import InMemoryPersonalOperativoRepository
from app.repositories.adapters.in_memory_usuario_repository import InMemoryUsuarioRepository
from app.services.security.jwt_tokens import crear_token_jwt


RUTA = "/api/v1/transporte/personal"
CUERPO = {
    "documento": "80123456",
    "nombre": "Carlos Rojas",
    "correo": "carlos.rojas@correo.com",
    "telefono": "3104567890",
    "rol": "CONDUCTOR",
    "licencia_conduccion": "C2-8801",
}


def proveer(objeto):
    return lambda: objeto


def sin_timestamp(cuerpo: dict) -> dict:
    assert isinstance(cuerpo.pop("timestamp"), str)
    return cuerpo


def encabezados(rol: str = "Administrador") -> dict[str, str]:
    return {"Authorization": f"Bearer {crear_token_jwt(2, rol)}"}


def error(mensaje: str, codigo: str) -> dict:
    return {"success": False, "message": mensaje, "errorCode": codigo, "data": None}


@pytest.fixture
def cliente():
    """Precondición: el documento 80123456 no está registrado."""
    app.dependency_overrides.clear()
    app.dependency_overrides[obtener_repositorio_usuarios] = proveer(InMemoryUsuarioRepository())
    app.dependency_overrides[obtener_repositorio_personal] = proveer(InMemoryPersonalOperativoRepository())
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def registrar(cliente: TestClient, rol_jwt="Administrador", **cambios):
    return cliente.post(RUTA, headers=encabezados(rol_jwt), json={**CUERPO, **cambios})


def cambiar_estado(cliente: TestClient, id_personal, estado="INACTIVO"):
    return cliente.patch(f"{RUTA}/{id_personal}/estado", headers=encabezados(), json={"estado": estado})


# ── Caso 1 y Caso 3 ─────────────────────────────────────────────────────


def test_caso1_registro_exitoso_de_un_conductor(cliente: TestClient) -> None:
    respuesta = registrar(cliente)

    assert respuesta.status_code == 201
    assert sin_timestamp(respuesta.json()) == {
        "success": True,
        "message": "Personal operativo registrado exitosamente",
        "errorCode": None,
        "data": {"id_personal": 1, "id_usuario": 1, "nombre": "Carlos Rojas", "rol": "CONDUCTOR", "estado": "ACTIVO"},
    }


def test_caso3_estructura_exacta(cliente: TestClient) -> None:
    cuerpo = registrar(cliente).json()

    assert set(cuerpo) == {"success", "message", "timestamp", "errorCode", "data"}
    data = cuerpo["data"]
    assert set(data) == {"id_personal", "id_usuario", "nombre", "rol", "estado"}
    assert isinstance(data["id_personal"], int) and isinstance(data["id_usuario"], int)
    for campo in ("nombre", "rol", "estado"):
        assert isinstance(data[campo], str), campo
    assert isinstance(cuerpo["message"], str) and cuerpo["success"] is True


# ── Caso 2: documento ya registrado ─────────────────────────────────────


def test_caso2_documento_ya_registrado(cliente: TestClient) -> None:
    registrar(cliente)
    respuesta = registrar(cliente, correo="otro@correo.com")

    assert respuesta.status_code == 409
    assert sin_timestamp(respuesta.json()) == error(
        "Ya existe una persona con el documento o el correo indicado", "CONFLICT"
    )


# ── Caso 4 y demás 400 ──────────────────────────────────────────────────


def test_caso4_conductor_sin_licencia(cliente: TestClient) -> None:
    cuerpo = {k: v for k, v in CUERPO.items() if k != "licencia_conduccion"}
    respuesta = cliente.post(RUTA, headers=encabezados(), json=cuerpo)

    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error(
        "Los conductores deben registrar la licencia de conducción", "BAD_REQUEST"
    )


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"rol": "ADMINISTRADOR"}, "El rol debe ser CONDUCTOR o GUIA"),
        ({"correo": "no-es-correo"}, "El correo no tiene un formato válido"),
        ({"telefono": None}, "Debe indicar el teléfono"),
    ],
)
def test_otros_datos_invalidos(cliente: TestClient, cambios, mensaje) -> None:
    respuesta = registrar(cliente, **cambios)
    assert (respuesta.status_code, respuesta.json()["message"]) == (400, mensaje)


def test_tipo_invalido_responde_400_en_espanol(cliente: TestClient) -> None:
    respuesta = registrar(cliente, documento=80123456)
    assert respuesta.status_code == 400
    assert sin_timestamp(respuesta.json()) == error("El documento debe tener entre 5 y 15 dígitos", "VALIDATION_ERROR")


# ── Caso 5 ──────────────────────────────────────────────────────────────


def test_caso5_falla_de_base_de_datos_responde_503(cliente: TestClient) -> None:
    class RepositorioCaido(InMemoryPersonalOperativoRepository):
        def registrar(self, personal):
            raise ConnectionError("BD no disponible")

    app.dependency_overrides[obtener_repositorio_personal] = proveer(RepositorioCaido())
    respuesta = registrar(cliente)

    assert respuesta.status_code == 503
    assert sin_timestamp(respuesta.json()) == error(
        "No fue posible registrar al personal operativo", "SERVICE_UNAVAILABLE"
    )


# ── Cambio de estado ────────────────────────────────────────────────────


def test_desactivar_y_activar(cliente: TestClient) -> None:
    registrar(cliente)
    respuesta = cambiar_estado(cliente, 1)
    assert respuesta.status_code == 200
    assert (respuesta.json()["message"], respuesta.json()["data"]["estado"]) == (
        "Estado del personal operativo actualizado exitosamente", "INACTIVO",
    )
    assert cambiar_estado(cliente, 1, "ACTIVO").json()["data"]["estado"] == "ACTIVO"


@pytest.mark.parametrize(("id_personal", "estado", "codigo"), [(99, "INACTIVO", 404), (1, "SUSPENDIDO", 400), ("abc", "INACTIVO", 400)])
def test_cambio_de_estado_invalido(cliente: TestClient, id_personal, estado, codigo) -> None:
    registrar(cliente)
    assert cambiar_estado(cliente, id_personal, estado).status_code == codigo


# ── Seguridad ───────────────────────────────────────────────────────────


def test_sin_token_responde_401(cliente: TestClient) -> None:
    assert cliente.post(RUTA, json=CUERPO).status_code == 401
    assert cliente.patch(f"{RUTA}/1/estado", json={"estado": "INACTIVO"}).status_code == 401


@pytest.mark.parametrize("rol", ["Cliente", "Conductor", "Guía"])
def test_rol_distinto_de_administrador_responde_403(cliente: TestClient, rol) -> None:
    assert registrar(cliente, rol_jwt=rol).status_code == 403
    assert cliente.patch(f"{RUTA}/1/estado", headers=encabezados(rol), json={"estado": "INACTIVO"}).status_code == 403


# ── Con los datos de demostración ───────────────────────────────────────


def test_demo_guia_con_tour_y_conductor_inactivo_en_hu22() -> None:
    app.dependency_overrides.clear()
    # Asignaciones de HU-22 en un repositorio aparte, para no tocar el compartido.
    app.dependency_overrides[obtener_repositorio_asignaciones_conductor] = proveer(InMemoryAsignacionConductorRepository())
    obtener_repositorio_personal.cache_clear()
    try:
        with TestClient(app) as c:
            guia = cambiar_estado(c, 3)
            assert guia.status_code == 409
            assert "tour del paquete 301" in guia.json()["message"]

            assert cambiar_estado(c, 2).status_code == 200  # conductor.otro (usuario 4)
            asignacion = c.put(
                "/api/v1/transporte/vehiculos/2/conductor",
                headers=encabezados(),
                json={"id_conductor": 4, "fecha_inicio": "2027-05-01", "fecha_fin": "2027-05-03"},
            )
            assert asignacion.status_code == 404
            assert cambiar_estado(c, 2, "ACTIVO").status_code == 200
            assert c.put(
                "/api/v1/transporte/vehiculos/2/conductor",
                headers=encabezados(),
                json={"id_conductor": 4, "fecha_inicio": "2027-05-01", "fecha_fin": "2027-05-03"},
            ).status_code == 200
    finally:
        app.dependency_overrides.clear()
        obtener_repositorio_usuarios().actualizar_estado(4, "ACTIVO")
        obtener_repositorio_personal.cache_clear()


# ── Documentación OpenAPI ───────────────────────────────────────────────


def test_openapi_documenta_los_endpoints(cliente: TestClient) -> None:
    paths = cliente.get("/openapi.json").json()["paths"]
    crear = paths[RUTA]["post"]
    assert set(crear["responses"]) == {"201", "400", "401", "403", "409", "503"}
    assert crear["requestBody"]["content"]["application/json"]["schema"]["$ref"].endswith("RegistrarPersonalRequest")
    exito = crear["responses"]["201"]["content"]["application/json"]["example"]
    assert (exito["data"]["nombre"], exito["data"]["estado"]) == ("Carlos Rojas", "ACTIVO")
    assert crear["responses"]["400"]["content"]["application/json"]["example"]["message"] == (
        "Los conductores deben registrar la licencia de conducción"
    )
    estado = paths[f"{RUTA}/{{id_personal}}/estado"]["patch"]
    assert set(estado["responses"]) == {"200", "400", "401", "403", "404", "409", "503"}
