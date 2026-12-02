from datetime import datetime

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.exceptions.listado_alojamientos import (
    ParametroListadoInvalidoError,
    PersistenciaListadoAlojamientosError,
)
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.use_cases.cargar_alojamientos_demostracion import (
    CargarAlojamientosDemostracion,
)
from app.services.use_cases.consultar_listado_alojamientos import (
    ConsultarListadoAlojamientosUseCase,
)


def hotel(id_alojamiento, nombre, id_municipio, precios, imagenes=(), estado="ACTIVO") -> Alojamiento:
    habitaciones = tuple(
        HabitacionAlojamiento(f"TIPO{i}", 2, 2, precio) for i, precio in enumerate(precios)
    )
    return Alojamiento(id_alojamiento, nombre, "Calle 1", id_municipio, habitaciones,
                       imagenes=imagenes, estado=estado)


@pytest.fixture
def territorios() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63))
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63))
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False)
    )
    return repo


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    repo = InMemoryAlojamientoRepository()
    for alojamiento in (
        hotel(31, "Hostal del Café", 63001, (120000.0,), ("https://cdn/31/a.jpg", "https://cdn/31/b.jpg")),
        hotel(27, "Hotel Aliado Central", 63001, (240000.0, 180000.0, 320000.0), ("https://cdn/27.jpg",)),
        hotel(40, "Cabañas Salento", 63690, (99500.5,)),
        hotel(41, "Inactivo", 63001, (50000.0,), estado="INACTIVO"),
        hotel(42, "En Calarcá", 63130, (70000.0,)),
        hotel(43, "Municipio fantasma", 99999, (70000.0,)),
    ):
        repo.crear_si_no_existe(alojamiento)
    return repo


@pytest.fixture
def caso(alojamientos, territorios) -> ConsultarListadoAlojamientosUseCase:
    return ConsultarListadoAlojamientosUseCase(alojamientos, territorios)


def ids(respuesta) -> list[int]:
    return [a.id_alojamiento for a in respuesta.data.alojamientos]


# ── Filtro por municipio ────────────────────────────────────────────────


def test_filtra_por_municipio(caso) -> None:
    respuesta = caso.ejecutar("63001")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de alojamientos exitosa"
    assert (respuesta.data.id_municipio, respuesta.data.pagina, respuesta.data.total) == (63001, 1, 2)
    assert ids(respuesta) == [27, 31]
    assert all(a.municipio == "Armenia" for a in respuesta.data.alojamientos)


def test_sin_municipio_lista_todos_los_activos_de_municipios_habilitados(caso) -> None:
    respuesta = caso.ejecutar()
    assert respuesta.data.id_municipio is None
    assert ids(respuesta) == [27, 31, 40]  # sin el inactivo, Calarcá ni el municipio inexistente


@pytest.mark.parametrize("id_municipio", [63130, 99999, 12345])
def test_municipio_sin_alojamientos_disponibles(caso, id_municipio) -> None:
    respuesta = caso.ejecutar(id_municipio)

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen alojamientos disponibles para los criterios indicados"
    assert (respuesta.data.id_municipio, respuesta.data.total, respuesta.data.alojamientos) == (id_municipio, 0, [])


def test_un_municipio_inhabilitado_despues_deja_de_listarse(caso, territorios) -> None:
    territorios.actualizar_disponibilidad_municipio(63690, False, datetime(2026, 12, 1))
    assert 40 not in ids(caso.ejecutar())


# ── precio_desde e imagen ───────────────────────────────────────────────


def test_precio_desde_es_el_menor_precio_por_noche(caso) -> None:
    tarjetas = {a.id_alojamiento: a for a in caso.ejecutar().data.alojamientos}
    assert tarjetas[27].precio_desde == 180000
    assert tarjetas[40].precio_desde == 99500.5


def test_imagen_principal_o_null(caso) -> None:
    tarjetas = {a.id_alojamiento: a for a in caso.ejecutar().data.alojamientos}
    assert tarjetas[31].imagen_url == "https://cdn/31/a.jpg"
    assert tarjetas[40].imagen_url is None


# ── Paginación ──────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("pagina", "tamano", "esperados"),
    [(1, 2, [27, 31]), (2, 2, [40]), ("2", "1", [31]), (1, 10, [27, 31, 40])],
)
def test_paginacion(caso, pagina, tamano, esperados) -> None:
    respuesta = caso.ejecutar(None, pagina, tamano)
    assert ids(respuesta) == esperados
    assert respuesta.data.total == 3  # total del filtro, no solo de la página
    assert respuesta.data.pagina == int(pagina)


def test_pagina_sin_resultados(caso) -> None:
    respuesta = caso.ejecutar(None, 5, 10)
    assert (respuesta.success, respuesta.data.total, respuesta.data.alojamientos) == (False, 3, [])


def test_valores_por_defecto(caso) -> None:
    respuesta = caso.ejecutar(None, "", None)
    assert respuesta.data.pagina == 1 and len(respuesta.data.alojamientos) == 3


# ── 400 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("parametros", "mensaje"),
    [
        ((None, "0", None), "El parámetro pagina debe ser un entero mayor a 0"),
        ((None, "-1", None), "El parámetro pagina debe ser un entero mayor a 0"),
        ((None, "uno", None), "El parámetro pagina debe ser un entero mayor a 0"),
        ((None, None, "0"), "El parámetro tamano debe ser un entero mayor a 0"),
        ((None, None, "2.5"), "El parámetro tamano debe ser un entero mayor a 0"),
        (("abc", None, None), "El parámetro id_municipio debe ser un entero positivo"),
        (("0", None, None), "El parámetro id_municipio debe ser un entero positivo"),
    ],
)
def test_parametros_invalidos(caso, parametros, mensaje) -> None:
    with pytest.raises(ParametroListadoInvalidoError, match=f"^{mensaje}$"):
        caso.ejecutar(*parametros)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("alojamientos", "listar_activos"), ("territorios", "obtener_municipio")],
)
def test_falla_de_base_de_datos(alojamientos, territorios, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"alojamientos": alojamientos, "territorios": territorios}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaListadoAlojamientosError, match="^No fue posible consultar los alojamientos$"):
        ConsultarListadoAlojamientosUseCase(alojamientos, territorios).ejecutar(63001)


# ── Datos de demostración ───────────────────────────────────────────────


def test_hoteles_demo(territorios) -> None:
    repo = InMemoryAlojamientoRepository()
    CargarAlojamientosDemostracion(repo).ejecutar()
    respuesta = ConsultarListadoAlojamientosUseCase(repo, territorios).ejecutar(63001)

    # 27 (HU-34/HU-35) y 31 (HU-40), los dos en Armenia.
    assert [(a.id_alojamiento, a.precio_desde) for a in respuesta.data.alojamientos] == [(27, 120000), (31, 120000)]
    assert respuesta.data.alojamientos[0].imagen_url.endswith("/27/principal.jpg")
