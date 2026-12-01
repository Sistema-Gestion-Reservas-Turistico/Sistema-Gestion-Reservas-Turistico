from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.paquete_turistico import PaqueteTuristico, Recomendacion
from app.domain.exceptions.paquete_turistico import (
    DatosPaqueteInvalidosError,
    IdentificadorPaqueteInvalidoError,
)
from app.domain.exceptions.recomendaciones_paquete import (
    PaquetePublicadoNoEncontradoError,
    PersistenciaRecomendacionesError,
)
from app.domain.models.paquete_turistico import RecomendacionCreate
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.services.use_cases.cargar_paquetes_demostracion import CargarPaquetesDemostracion
from app.services.use_cases.consultar_recomendaciones_paquete import (
    ConsultarRecomendacionesPaqueteUseCase,
)
from app.services.use_cases.estructurar_paquete_turistico import _validar_recomendaciones


PAQUETE = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 4, 9),
    fecha_fin=date(2027, 4, 12),
    cupo_maximo=20,
    condiciones="",
    estado="PUBLICADO",
    recomendaciones=(
        Recomendacion("EQUIPO", "Linterna frontal"),
        Recomendacion("CALZADO", "Botas de senderismo"),
        Recomendacion("ROPA", "Chaqueta impermeable"),
        Recomendacion("EQUIPO", "Bastones"),
        Recomendacion("ROPA", "Guantes"),
    ),
)


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    repo = InMemoryPaqueteTuristicoRepository()
    repo.crear_si_no_existe(PAQUETE)
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Sin recos", recomendaciones=()))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=303, nombre="Borrador", estado="BORRADOR"))
    return repo


@pytest.fixture
def caso(paquetes) -> ConsultarRecomendacionesPaqueteUseCase:
    return ConsultarRecomendacionesPaqueteUseCase(paquetes)


# ── Agrupamiento por tipo ───────────────────────────────────────────────


def test_agrupa_por_tipo_conservando_el_orden_registrado(caso) -> None:
    respuesta = caso.ejecutar("301")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de recomendaciones exitosa"
    assert (respuesta.data.id_paquete, respuesta.data.total) == (301, 5)
    assert [(r.tipo, r.descripcion) for r in respuesta.data.recomendaciones] == [
        ("ROPA", "Chaqueta impermeable"),
        ("ROPA", "Guantes"),
        ("CALZADO", "Botas de senderismo"),
        ("EQUIPO", "Linterna frontal"),
        ("EQUIPO", "Bastones"),
    ]


def test_paquete_sin_recomendaciones(caso) -> None:
    respuesta = caso.ejecutar(302)

    assert respuesta.success is False
    assert respuesta.mensaje == "El paquete no tiene recomendaciones registradas"
    assert (respuesta.data.id_paquete, respuesta.data.total, respuesta.data.recomendaciones) == (302, 0, [])


# ── Exclusión de paquetes no publicados y 400 ───────────────────────────


@pytest.mark.parametrize("id_paquete", [303, 9999])
def test_paquete_no_publicado_o_inexistente(caso, id_paquete) -> None:
    with pytest.raises(
        PaquetePublicadoNoEncontradoError,
        match="^No existe un paquete publicado con el identificador indicado$",
    ):
        caso.ejecutar(id_paquete)


@pytest.mark.parametrize("id_paquete", ["abc", "0", "-1", "3.5", True])
def test_identificador_invalido(caso, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError, match="^El identificador del paquete no es válido$"):
        caso.ejecutar(id_paquete)


def test_falla_de_base_de_datos(paquetes) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    paquetes.obtener_por_id = caer

    with pytest.raises(
        PersistenciaRecomendacionesError,
        match="^No fue posible consultar las recomendaciones del paquete$",
    ):
        ConsultarRecomendacionesPaqueteUseCase(paquetes).ejecutar(301)


# ── Registro de recomendaciones en HU-46 ────────────────────────────────


def test_validacion_normaliza_y_quita_repetidas() -> None:
    validadas = _validar_recomendaciones([
        RecomendacionCreate(" calzado ", "  Botas   de senderismo "),
        RecomendacionCreate("CALZADO", "botas de senderismo"),
        RecomendacionCreate("Equipo", "Linterna"),
    ])
    assert validadas == (
        Recomendacion("CALZADO", "Botas de senderismo"),
        Recomendacion("EQUIPO", "Linterna"),
    )


@pytest.mark.parametrize("recomendaciones", [None, []])
def test_las_recomendaciones_son_opcionales(recomendaciones) -> None:
    assert _validar_recomendaciones(recomendaciones) == ()


@pytest.mark.parametrize(
    ("recomendacion", "mensaje"),
    [
        (RecomendacionCreate("COMIDA", "Snacks"), "El tipo de recomendación debe ser ROPA, CALZADO o EQUIPO"),
        (RecomendacionCreate(None, "Snacks"), "El tipo de recomendación debe ser ROPA, CALZADO o EQUIPO"),
        (RecomendacionCreate("ROPA", "  "), "Cada recomendación debe tener una descripción"),
        (RecomendacionCreate("ROPA", None), "Cada recomendación debe tener una descripción"),
    ],
)
def test_recomendacion_invalida(recomendacion, mensaje) -> None:
    with pytest.raises(DatosPaqueteInvalidosError, match=f"^{mensaje}$"):
        _validar_recomendaciones([recomendacion])


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion() -> None:
    repo = InMemoryPaqueteTuristicoRepository()
    CargarPaquetesDemostracion(repo).ejecutar()
    caso = ConsultarRecomendacionesPaqueteUseCase(repo)

    assert [r.descripcion for r in caso.ejecutar(301).data.recomendaciones] == [
        "Chaqueta impermeable", "Botas de senderismo", "Linterna frontal",
    ]
    assert caso.ejecutar(302).success is False
    with pytest.raises(PaquetePublicadoNoEncontradoError):
        caso.ejecutar(303)  # BORRADOR
