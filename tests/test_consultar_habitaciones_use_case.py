from datetime import date

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
)
from app.domain.exceptions.habitaciones_alojamiento import (
    PersistenciaHabitacionesError,
    PersonasInvalidasError,
)
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.repositories.adapters.disponibilidad_hotel_interna import DisponibilidadHotelInterna
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_alojamientos_demostracion import (
    CargarAlojamientosDemostracion,
)
from app.services.use_cases.cargar_parametros_alojamiento_alimentacion import (
    CargarParametrosAlojamientoAlimentacion,
)
from app.services.use_cases.consultar_habitaciones_alojamiento import (
    ConsultarHabitacionesAlojamientoUseCase,
)


HOY = date(2026, 12, 1)
HABITACIONES_27 = (
    HabitacionAlojamiento("SENCILLA", 8, 1, 120000.0),
    HabitacionAlojamiento("DOBLE", 20, 2, 180000.0),
    HabitacionAlojamiento("FAMILIAR", 3, 4, 320000.0),
    HabitacionAlojamiento("TRIPLE", 6, 3, 260000.0),
    HabitacionAlojamiento("SUITE_PRESIDENCIAL", 1, 4, 900000.5),
)


class DisponibilidadFija(DisponibilidadHotelService):
    """API_INT_DispoHotel simulada que registra las consultas."""

    def __init__(self, libres: int = 5, falla: Exception | None = None) -> None:
        self.libres, self.falla = libres, falla
        self.consultas = []

    def habitaciones_libres(self, id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida):
        self.consultas.append((id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida))
        if self.falla:
            raise self.falla
        return self.libres


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_HABITACION: SENCILLA, FAMILIAR, DOBLE y TRIPLE (HU-04)."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosAlojamientoAlimentacion(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    repo = InMemoryAlojamientoRepository()
    repo.crear_si_no_existe(Alojamiento(27, "Hotel 27", "Calle 1", 63001, HABITACIONES_27))
    repo.crear_si_no_existe(Alojamiento(29, "Inactivo", "Calle 3", 63001, HABITACIONES_27, estado="INACTIVO"))
    return repo


@pytest.fixture
def asignaciones() -> InMemoryAsignacionAlojamientoRepository:
    return InMemoryAsignacionAlojamientoRepository()


@pytest.fixture
def caso(alojamientos, valores, asignaciones) -> ConsultarHabitacionesAlojamientoUseCase:
    return ConsultarHabitacionesAlojamientoUseCase(
        alojamientos, valores, DisponibilidadHotelInterna(alojamientos, asignaciones), hoy=lambda: HOY
    )


def tipos(respuesta) -> list[str]:
    return [h.tipo_habitacion for h in respuesta.data.habitaciones]


# ── Filtro por capacidad ────────────────────────────────────────────────


def test_para_tres_personas_excluye_las_pequenas(caso) -> None:
    respuesta = caso.ejecutar("27", "3")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de habitaciones exitosa"
    assert (respuesta.data.id_alojamiento, respuesta.data.personas) == (27, 3)
    assert tipos(respuesta) == ["TRIPLE", "FAMILIAR", "SUITE_PRESIDENCIAL"]
    assert "SENCILLA" not in tipos(respuesta) and "DOBLE" not in tipos(respuesta)
    triple = respuesta.data.habitaciones[0]
    assert (triple.nombre, triple.capacidad_personas, triple.disponibles, triple.precio_noche) == (
        "Triple", 3, 6, 260000,
    )


def test_la_capacidad_igual_al_grupo_cabe(caso) -> None:
    assert tipos(caso.ejecutar(27, 4)) == ["FAMILIAR", "SUITE_PRESIDENCIAL"]


def test_sin_personas_devuelve_todos_ordenados_por_capacidad(caso) -> None:
    respuesta = caso.ejecutar(27)
    assert respuesta.data.personas is None
    assert tipos(respuesta) == ["SENCILLA", "DOBLE", "TRIPLE", "FAMILIAR", "SUITE_PRESIDENCIAL"]


def test_a_igual_capacidad_primero_la_mas_barata(caso) -> None:
    familiar, suite = caso.ejecutar(27, 4).data.habitaciones
    assert familiar.precio_noche < suite.precio_noche


def test_nombre_de_respaldo_y_precio_con_decimales(caso) -> None:
    suite = caso.ejecutar(27, 4).data.habitaciones[1]
    assert (suite.nombre, suite.precio_noche) == ("Suite presidencial", 900000.5)


def test_ningun_tipo_cubre_al_grupo(caso) -> None:
    respuesta = caso.ejecutar(27, 12)

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen habitaciones para el número de personas indicado"
    assert (respuesta.data.personas, respuesta.data.total, respuesta.data.habitaciones) == (12, 0, [])


# ── Cálculo de habitaciones disponibles ─────────────────────────────────


def test_disponibles_descuenta_lo_asignado_esta_noche(caso, asignaciones) -> None:
    asignaciones.crear(AsignacionAlojamiento(0, 301, 27, "TRIPLE", 4, date(2026, 11, 30), date(2026, 12, 3)), 6)
    triple = caso.ejecutar(27, 3).data.habitaciones[0]
    assert triple.disponibles == 2


@pytest.mark.parametrize(
    ("ingreso", "salida"),
    [(date(2026, 11, 28), date(2026, 12, 1)), (date(2026, 12, 2), date(2026, 12, 5))],
)
def test_asignaciones_que_no_ocupan_esta_noche_no_cuentan(caso, asignaciones, ingreso, salida) -> None:
    # Una sale hoy (la noche de hoy queda libre); la otra empieza mañana.
    asignaciones.crear(AsignacionAlojamiento(0, 301, 27, "TRIPLE", 4, ingreso, salida), 6)
    assert caso.ejecutar(27, 3).data.habitaciones[0].disponibles == 6


def test_consulta_api_int_dispo_hotel_para_la_noche_de_hoy(alojamientos, valores) -> None:
    dispo = DisponibilidadFija(libres=2)
    ConsultarHabitacionesAlojamientoUseCase(alojamientos, valores, dispo, hoy=lambda: HOY).ejecutar(27, 4)
    assert dispo.consultas == [
        (27, "FAMILIAR", date(2026, 12, 1), date(2026, 12, 2)),
        (27, "SUITE_PRESIDENCIAL", date(2026, 12, 1), date(2026, 12, 2)),
    ]


# ── 400 / 404 ───────────────────────────────────────────────────────────


@pytest.mark.parametrize("personas", ["0", 0, "-2", "dos", "2.5", True])
def test_personas_invalidas(caso, personas) -> None:
    with pytest.raises(PersonasInvalidasError, match="^El número de personas debe ser un entero mayor a 0$"):
        caso.ejecutar(27, personas)


@pytest.mark.parametrize("personas", [None, "", "  "])
def test_personas_vacio_no_filtra(caso, personas) -> None:
    assert caso.ejecutar(27, personas).data.total == 5


@pytest.mark.parametrize("id_alojamiento", ["abc", "0"])
def test_identificador_invalido(caso, id_alojamiento) -> None:
    with pytest.raises(IdentificadorAlojamientoInvalidoError):
        caso.ejecutar(id_alojamiento, 3)


@pytest.mark.parametrize("id_alojamiento", [9999, 29])
def test_alojamiento_inexistente_o_inactivo(caso, id_alojamiento) -> None:
    with pytest.raises(AlojamientoActivoNoEncontradoError):
        caso.ejecutar(id_alojamiento, 3)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("repositorio", "metodo"), [("alojamientos", "obtener_por_id"), ("valores", "listar")])
def test_falla_de_base_de_datos(alojamientos, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"alojamientos": alojamientos, "valores": valores}[repositorio], metodo, caer)
    caso = ConsultarHabitacionesAlojamientoUseCase(alojamientos, valores, DisponibilidadFija(), hoy=lambda: HOY)

    with pytest.raises(PersistenciaHabitacionesError, match="^No fue posible consultar los tipos de habitación$"):
        caso.ejecutar(27, 3)


def test_api_int_dispo_hotel_caida(alojamientos, valores) -> None:
    caso = ConsultarHabitacionesAlojamientoUseCase(
        alojamientos, valores, DisponibilidadFija(falla=TimeoutError()), hoy=lambda: HOY
    )
    with pytest.raises(PersistenciaHabitacionesError):
        caso.ejecutar(27, 3)


# ── Datos de demostración ───────────────────────────────────────────────


def test_hotel_demo_27(valores) -> None:
    repo = InMemoryAlojamientoRepository()
    CargarAlojamientosDemostracion(repo).ejecutar()
    dispo = DisponibilidadHotelInterna(repo, InMemoryAsignacionAlojamientoRepository())
    respuesta = ConsultarHabitacionesAlojamientoUseCase(repo, valores, dispo, hoy=lambda: HOY).ejecutar(27, 3)

    assert [(h.tipo_habitacion, h.disponibles, h.precio_noche) for h in respuesta.data.habitaciones] == [
        ("TRIPLE", 6, 260000), ("FAMILIAR", 3, 320000),
    ]
