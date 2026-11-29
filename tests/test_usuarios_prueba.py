"""Usuarios de prueba sembrados al arrancar para probar en Swagger."""

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies.transporte_rutas import obtener_repositorio_vehiculos
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.main import app
from app.services.use_cases.cargar_parametros_usuarios import (
    CORREO_ADMIN_PRUEBA,
    CORREO_CLIENTE_PRUEBA,
    PASSWORD_PRUEBA,
)
from app.services.use_cases.cargar_rutas_transporte import CORREO_CONDUCTOR_DEMO


@pytest.fixture
def cliente():
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        yield test_client


def iniciar_sesion(cliente: TestClient, correo: str) -> dict:
    respuesta = cliente.post(
        "/api/v1/auth/login", json={"correo": correo, "password": PASSWORD_PRUEBA}
    )
    assert respuesta.status_code == 200, respuesta.json()
    return respuesta.json()["data"]


@pytest.mark.parametrize(
    ("correo", "rol"),
    [
        (CORREO_ADMIN_PRUEBA, "Administrador"),
        (CORREO_CLIENTE_PRUEBA, "Cliente"),
        (CORREO_CONDUCTOR_DEMO, "Conductor"),
    ],
)
def test_cada_usuario_de_prueba_inicia_sesion_con_su_rol(cliente: TestClient, correo, rol) -> None:
    iniciar_sesion(cliente, correo)
    assert obtener_repositorio_usuarios().buscar_por_correo(correo).rol == rol


def test_token_del_admin_de_prueba_sirve_en_endpoints_de_administrador(cliente: TestClient) -> None:
    obtener_repositorio_vehiculos.cache_clear()
    try:
        token = iniciar_sesion(cliente, CORREO_ADMIN_PRUEBA)["token"]
        respuesta = cliente.post(
            "/api/v1/transporte/vehiculos",
            headers={"Authorization": f"Bearer {token}"},
            json={"placa": "ADM001", "marca": "Chevrolet", "modelo_anio": 2023,
                  "capacidad": 35, "tipo_vehiculo": "BUS"},
        )
        assert respuesta.status_code == 201
    finally:
        obtener_repositorio_vehiculos.cache_clear()


def test_token_del_cliente_de_prueba_no_sirve_en_endpoints_de_administrador(cliente: TestClient) -> None:
    token = iniciar_sesion(cliente, CORREO_CLIENTE_PRUEBA)["token"]
    respuesta = cliente.post(
        "/api/v1/transporte/vehiculos",
        headers={"Authorization": f"Bearer {token}"},
        json={"placa": "CLI001"},
    )
    assert respuesta.status_code == 403


def test_el_registro_publico_nunca_crea_administradores(cliente: TestClient) -> None:
    respuesta = cliente.post(
        "/api/v1/usuarios/registro",
        json={
            "tipo_documento": "CC",
            "numero_documento": "99887766",
            "nombres": "Intento",
            "apellidos": "Admin",
            "correo": "intento.admin@correo.com",
            "password": "Viaje2026*",
            "acepta_tratamiento_datos": True,
            "rol": "Administrador",
        },
    )
    assert respuesta.status_code == 201
    # El campo "rol" enviado se ignora: la cuenta queda como Cliente.
    usuario = obtener_repositorio_usuarios().buscar_por_correo("intento.admin@correo.com")
    assert usuario.rol == "Cliente"
