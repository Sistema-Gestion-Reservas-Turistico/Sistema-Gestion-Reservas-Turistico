from datetime import date, datetime, timedelta, timezone

import pytest

from app.domain.entities.ajuste_alojamiento import AjusteAlojamiento
from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.exceptions.ajuste_alojamiento import (
    AlojamientoEnVariosHotelesError,
    DatosAjusteInvalidosError,
    PaqueteSinAlojamientoError,
    PersistenciaAjusteError,
    SinDisponibilidadAjusteError,
)
from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.domain.models.ajuste_alojamiento import RegistrarAjusteCreate
from app.repositories.adapters.disponibilidad_hotel_interna import DisponibilidadHotelInterna
from app.repositories.adapters.in_memory_ajuste_alojamiento_repository import (
    InMemoryAjusteAlojamientoRepository,
)
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.services.use_cases.registrar_ajuste_alojamiento import RegistrarAjusteAlojamientoUseCase


AHORA = datetime(2026, 12, 1, 9, 30, tzinfo=timezone(timedelta(hours=-5)))
INGRESO, SALIDA = date(2027, 2, 5), date(2027, 2, 8)
CAMBIO = RegistrarAjusteCreate(301, "CAMBIO", 31, "Overbooking del hotel")


class DispoFija(DisponibilidadHotelService):
    def __init__(self, libres: int = 50, falla: Exception | None = None) -> None:
        self.libres, self.falla = libres, falla
        self.consultas = []

    def habitaciones_libres(self, id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida):
        self.consultas.append((id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida))
        if self.falla:
            raise self.falla
        return self.libres


def hotel(id_alojamiento, dobles, estado="ACTIVO") -> Alojamiento:
    return Alojamiento(id_alojamiento, f"Hotel {id_alojamiento}", "Calle 1", 63001,
                       (HabitacionAlojamiento("DOBLE", dobles, 2, 150000.0),), estado=estado)


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    repo = InMemoryAlojamientoRepository()
    for alojamiento in (hotel(27, 20), hotel(31, 10), hotel(32, 3), hotel(33, 10, estado="INACTIVO")):
        repo.crear_si_no_existe(alojamiento)
    repo.crear_si_no_existe(Alojamiento(28, "Sin dobles", "Calle 2", 63001, (HabitacionAlojamiento("SENCILLA", 9, 1, 1.0),)))
    return repo


@pytest.fixture
def asignaciones() -> InMemoryAsignacionAlojamientoRepository:
    repo = InMemoryAsignacionAlojamientoRepository()
    repo.crear(AsignacionAlojamiento(0, 301, 27, "DOBLE", 5, INGRESO, SALIDA), 20)
    return repo


@pytest.fixture
def ajustes() -> InMemoryAjusteAlojamientoRepository:
    return InMemoryAjusteAlojamientoRepository()


@pytest.fixture
def caso(asignaciones, alojamientos, ajustes) -> RegistrarAjusteAlojamientoUseCase:
    return RegistrarAjusteAlojamientoUseCase(
        asignaciones, alojamientos, DisponibilidadHotelInterna(alojamientos, asignaciones), ajustes, ahora=lambda: AHORA
    )


def libres(alojamientos, asignaciones, id_alojamiento) -> int:
    return DisponibilidadHotelInterna(alojamientos, asignaciones).habitaciones_libres(id_alojamiento, "DOBLE", INGRESO, SALIDA)


# ── Los tres tipos de ajuste ────────────────────────────────────────────


def test_cambio_de_alojamiento(caso, asignaciones, alojamientos) -> None:
    respuesta = caso.ejecutar(CAMBIO)

    assert respuesta.mensaje == "Ajuste de alojamiento registrado exitosamente"
    d = respuesta.data
    assert (d.id_ajuste, d.id_paquete, d.tipo_ajuste) == (1, 301, "CAMBIO")
    assert (d.id_alojamiento_anterior, d.id_alojamiento_nuevo, d.estado_asignacion) == (27, 31, "AJUSTADA")
    asignacion = asignaciones.listar_por_paquete(301)[0]
    assert (asignacion.id_alojamiento, asignacion.estado_asignacion, asignacion.vigente) == (31, "AJUSTADA", True)
    # Las habitaciones pasan del 27 al 31.
    assert (libres(alojamientos, asignaciones, 27), libres(alojamientos, asignaciones, 31)) == (20, 5)


def test_traslado(caso) -> None:
    d = caso.ejecutar(RegistrarAjusteCreate(301, " traslado ", 31, "Cierre por mantenimiento")).data
    assert (d.tipo_ajuste, d.id_alojamiento_nuevo, d.estado_asignacion) == ("TRASLADO", 31, "AJUSTADA")


def test_cancelacion_libera_las_habitaciones(caso, asignaciones, alojamientos) -> None:
    assert libres(alojamientos, asignaciones, 27) == 15
    d = caso.ejecutar(RegistrarAjusteCreate(301, "CANCELACION", None, "El grupo canceló")).data

    assert (d.tipo_ajuste, d.id_alojamiento_anterior, d.id_alojamiento_nuevo, d.estado_asignacion) == (
        "CANCELACION", 27, None, "CANCELADA",
    )
    assert asignaciones.listar_por_paquete(301)[0].estado_asignacion == "CANCELADA"
    assert libres(alojamientos, asignaciones, 27) == 20


def test_cancelacion_ignora_el_alojamiento_nuevo(caso) -> None:
    assert caso.ejecutar(RegistrarAjusteCreate(301, "CANCELACION", 31, "x")).data.id_alojamiento_nuevo is None


def test_ajustes_sucesivos(caso) -> None:
    caso.ejecutar(CAMBIO)
    d = caso.ejecutar(RegistrarAjusteCreate(301, "TRASLADO", 27, "Vuelve al original")).data
    assert (d.id_ajuste, d.id_alojamiento_anterior, d.id_alojamiento_nuevo) == (2, 31, 27)


# ── Registro del motivo y la fecha ──────────────────────────────────────


def test_registra_motivo_y_fecha(caso, ajustes) -> None:
    caso.ejecutar(RegistrarAjusteCreate(301, "CAMBIO", 31, "  Overbooking   del hotel "))
    assert ajustes.listar_por_paquete(301) == [
        AjusteAlojamiento(1, 301, "CAMBIO", 27, 31, "Overbooking del hotel", AHORA, "AJUSTADA"),
    ]


@pytest.mark.parametrize("motivo", [None, "", "   "])
def test_motivo_obligatorio(caso, motivo) -> None:
    with pytest.raises(DatosAjusteInvalidosError, match="^Debe indicar el motivo del ajuste$"):
        caso.ejecutar(RegistrarAjusteCreate(301, "CAMBIO", 31, motivo))


# ── API_INT_DispoHotel ──────────────────────────────────────────────────


def test_consulta_api_int_dispo_hotel_con_las_fechas_del_grupo(asignaciones, alojamientos, ajustes) -> None:
    dispo = DispoFija()
    RegistrarAjusteAlojamientoUseCase(asignaciones, alojamientos, dispo, ajustes).ejecutar(CAMBIO)
    assert dispo.consultas == [(31, "DOBLE", INGRESO, SALIDA)]


@pytest.mark.parametrize("id_nuevo", [32, 28])  # solo 3 dobles; sin dobles
def test_alojamiento_nuevo_sin_habitaciones(caso, asignaciones, id_nuevo) -> None:
    with pytest.raises(
        SinDisponibilidadAjusteError,
        match="^El alojamiento nuevo no tiene habitaciones disponibles para las fechas del grupo$",
    ):
        caso.ejecutar(RegistrarAjusteCreate(301, "CAMBIO", id_nuevo, "x"))
    assert asignaciones.listar_por_paquete(301)[0].id_alojamiento == 27  # sin cambios


def test_otra_solicitud_toma_las_habitaciones_al_guardar(asignaciones, alojamientos, ajustes) -> None:
    # API_INT_DispoHotel dijo que había, pero al guardar ya no alcanzan.
    asignaciones.crear(AsignacionAlojamiento(0, 999, 31, "DOBLE", 8, INGRESO, SALIDA), 10)
    caso = RegistrarAjusteAlojamientoUseCase(asignaciones, alojamientos, DispoFija(libres=50), ajustes)
    with pytest.raises(SinDisponibilidadAjusteError):
        caso.ejecutar(CAMBIO)


# ── Validaciones ────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (RegistrarAjusteCreate(301, "CAMBIO"), "Para un cambio o traslado debe indicar el nuevo alojamiento"),
        (RegistrarAjusteCreate(301, "TRASLADO", None, "x"), "Para un cambio o traslado debe indicar el nuevo alojamiento"),
        (RegistrarAjusteCreate(None, "CAMBIO", 31, "x"), "Debe indicar el paquete"),
        (RegistrarAjusteCreate(0, "CAMBIO", 31, "x"), "El identificador del paquete debe ser un entero positivo"),
        (RegistrarAjusteCreate(301, None, 31, "x"), "El tipo de ajuste debe ser CAMBIO, TRASLADO o CANCELACION"),
        (RegistrarAjusteCreate(301, "MUDANZA", 31, "x"), "El tipo de ajuste debe ser CAMBIO, TRASLADO o CANCELACION"),
        (RegistrarAjusteCreate(301, "CAMBIO", -1, "x"), "El identificador del alojamiento nuevo debe ser un entero positivo"),
        (RegistrarAjusteCreate(301, "CAMBIO", 27, "x"), "El alojamiento nuevo debe ser distinto del actual"),
    ],
)
def test_datos_invalidos(caso, datos, mensaje) -> None:
    with pytest.raises(DatosAjusteInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(datos)


def test_paquete_sin_alojamiento(caso) -> None:
    with pytest.raises(PaqueteSinAlojamientoError, match="^El paquete no tiene un alojamiento asignado$"):
        caso.ejecutar(RegistrarAjusteCreate(9999, "CAMBIO", 31, "x"))


def test_despues_de_cancelar_ya_no_tiene_alojamiento(caso) -> None:
    caso.ejecutar(RegistrarAjusteCreate(301, "CANCELACION", None, "x"))
    with pytest.raises(PaqueteSinAlojamientoError):
        caso.ejecutar(CAMBIO)


@pytest.mark.parametrize("id_nuevo", [33, 999])
def test_alojamiento_nuevo_inactivo_o_inexistente(caso, id_nuevo) -> None:
    with pytest.raises(AlojamientoActivoNoEncontradoError):
        caso.ejecutar(RegistrarAjusteCreate(301, "CAMBIO", id_nuevo, "x"))


def test_habitaciones_en_varios_hoteles(caso, asignaciones) -> None:
    asignaciones.crear(AsignacionAlojamiento(0, 301, 32, "DOBLE", 1, INGRESO, SALIDA), 3)
    with pytest.raises(AlojamientoEnVariosHotelesError):
        caso.ejecutar(CAMBIO)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("asignaciones", "listar_por_paquete"), ("asignaciones", "actualizar"), ("ajustes", "registrar"), ("alojamientos", "obtener_por_id")],
)
def test_falla_de_base_de_datos(asignaciones, alojamientos, ajustes, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"asignaciones": asignaciones, "alojamientos": alojamientos, "ajustes": ajustes}[repositorio], metodo, caer)
    caso = RegistrarAjusteAlojamientoUseCase(asignaciones, alojamientos, DispoFija(), ajustes)

    with pytest.raises(PersistenciaAjusteError, match="^No fue posible registrar el ajuste de alojamiento$"):
        caso.ejecutar(CAMBIO)


def test_api_int_dispo_hotel_no_responde(asignaciones, alojamientos, ajustes) -> None:
    caso = RegistrarAjusteAlojamientoUseCase(asignaciones, alojamientos, DispoFija(falla=TimeoutError()), ajustes)
    with pytest.raises(PersistenciaAjusteError):
        caso.ejecutar(CAMBIO)
