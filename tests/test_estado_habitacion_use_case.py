from datetime import datetime

import pytest

from app.domain.entities.huesped import (
    LIMPIEZA_EN_LIMPIEZA,
    LIMPIEZA_FUERA_DE_SERVICIO,
    OCUPACION_OCUPADA,
    Habitacion,
    Huesped,
)
from app.domain.exceptions.estado_habitacion import (
    DatosEstadoHabitacionInvalidosError,
    HabitacionNoEncontradaError,
    HabitacionOcupadaFueraDeServicioError,
    PersistenciaEstadoHabitacionError,
)
from app.domain.exceptions.traslado_habitacion import HabitacionNoDisponibleError
from app.domain.models.traslado_habitacion import TrasladarHuespedCreate
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.services.use_cases.actualizar_estado_habitacion import ActualizarEstadoHabitacionUseCase
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.trasladar_huesped_habitacion import TrasladarHuespedHabitacionUseCase


AHORA = datetime(2027, 2, 6, 11, 0, tzinfo=ZONA_HORARIA_COLOMBIA)


@pytest.fixture
def repo() -> InMemoryHuespedRepository:
    r = InMemoryHuespedRepository()
    r.crear_habitacion_si_no_existe(Habitacion(101, 27, "101", "DOBLE", 2))
    r.crear_habitacion_si_no_existe(Habitacion(102, 27, "102", "DOBLE", 2, ocupacion=OCUPACION_OCUPADA))
    r.crear_habitacion_si_no_existe(Habitacion(103, 27, "103", "DOBLE", 2, limpieza=LIMPIEZA_EN_LIMPIEZA))
    return r


def cambiar(repo, id_habitacion=101, estado="EN_LIMPIEZA", ahora=AHORA):
    return ActualizarEstadoHabitacionUseCase(repo, lambda: ahora).ejecutar(id_habitacion, estado)


# ── Estados permitidos ──────────────────────────────────────────────────


def test_pasa_a_limpieza(repo) -> None:
    respuesta = cambiar(repo)
    data = respuesta.data
    assert respuesta.mensaje == "Estado de la habitación actualizado exitosamente"
    assert (data.id_habitacion, data.numero, data.estado_limpieza, data.disponible_para_huespedes) == (101, "101", "EN_LIMPIEZA", False)
    assert data.fecha_actualizacion == "2027-02-06T11:00:00-05:00"
    assert repo.obtener_habitacion(101).limpieza == "EN_LIMPIEZA"


@pytest.mark.parametrize("estado", ["limpia", " En_Limpieza ", "FUERA_DE_SERVICIO"])
def test_acepta_los_tres_estados_sin_importar_mayusculas(repo, estado) -> None:
    assert cambiar(repo, 103, estado).data.estado_limpieza == estado.strip().upper()


@pytest.mark.parametrize(
    ("estado", "mensaje"),
    [
        ("SUCIA", "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO"),
        (5, "El estado debe ser LIMPIA, EN_LIMPIEZA o FUERA_DE_SERVICIO"),
        (None, "Debe indicar el estado de limpieza"),
        ("  ", "Debe indicar el estado de limpieza"),
    ],
)
def test_estado_invalido(repo, estado, mensaje) -> None:
    with pytest.raises(DatosEstadoHabitacionInvalidosError, match=mensaje):
        cambiar(repo, estado=estado)


@pytest.mark.parametrize("id_habitacion", ["abc", "0", -1])
def test_id_invalido(repo, id_habitacion) -> None:
    with pytest.raises(DatosEstadoHabitacionInvalidosError, match="El identificador de la habitación no es válido"):
        cambiar(repo, id_habitacion)


# ── disponible_para_huespedes ───────────────────────────────────────────


@pytest.mark.parametrize(
    ("id_habitacion", "estado", "disponible"),
    [
        (103, "LIMPIA", True),          # libre y limpia
        (101, "EN_LIMPIEZA", False),
        (101, "FUERA_DE_SERVICIO", False),
        (102, "EN_LIMPIEZA", False),    # ocupada
    ],
)
def test_disponible_para_huespedes(repo, id_habitacion, estado, disponible) -> None:
    assert cambiar(repo, id_habitacion, estado).data.disponible_para_huespedes is disponible


def test_ocupada_y_limpia_no_esta_disponible(repo) -> None:
    respuesta = cambiar(repo, 102, "LIMPIA")
    assert (respuesta.data.estado_limpieza, respuesta.data.disponible_para_huespedes) == ("LIMPIA", False)


# ── Reglas ──────────────────────────────────────────────────────────────


def test_ocupada_no_pasa_a_fuera_de_servicio(repo) -> None:
    repo.actualizar_limpieza(102, LIMPIEZA_EN_LIMPIEZA, AHORA)
    with pytest.raises(HabitacionOcupadaFueraDeServicioError, match="Una habitación ocupada no puede pasar a FUERA_DE_SERVICIO"):
        cambiar(repo, 102, LIMPIEZA_FUERA_DE_SERVICIO)
    assert repo.obtener_habitacion(102).limpieza == "EN_LIMPIEZA"


def test_mismo_estado_responde_sin_cambios(repo) -> None:
    cambiar(repo, ahora=AHORA)
    despues = datetime(2027, 2, 6, 12, 0, tzinfo=ZONA_HORARIA_COLOMBIA)
    respuesta = cambiar(repo, ahora=despues)
    assert respuesta.mensaje == "La habitación ya tenía el estado solicitado; no se realizaron cambios"
    assert respuesta.data.fecha_actualizacion == "2027-02-06T11:00:00-05:00"  # la del último cambio


def test_mismo_estado_ocupada_fuera_de_servicio_no_aplica(repo) -> None:
    # 102 ya está LIMPIA: pedir LIMPIA de nuevo no es error aunque esté ocupada.
    assert cambiar(repo, 102, "LIMPIA").data.estado_limpieza == "LIMPIA"


def test_habitacion_inexistente(repo) -> None:
    with pytest.raises(HabitacionNoEncontradaError, match="No existe una habitación con el identificador indicado"):
        cambiar(repo, 9999, "LIMPIA")


def test_falla_de_base_de_datos() -> None:
    class Caido(InMemoryHuespedRepository):
        def actualizar_limpieza(self, id_habitacion, estado, ahora):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaEstadoHabitacionError, match="No fue posible actualizar el estado de la habitación"):
        cambiar(Caido())


# ── Integración con HU-38 ───────────────────────────────────────────────


def test_limpiar_la_habitacion_anterior_la_habilita_para_un_traslado(repo) -> None:
    repo.crear_si_no_existe(Huesped(7001, "Laura", 301, 5, id_habitacion=102))
    trasladar = TrasladarHuespedHabitacionUseCase(repo, lambda: AHORA)
    with pytest.raises(HabitacionNoDisponibleError, match="está EN_LIMPIEZA"):
        trasladar.ejecutar(7001, 5, TrasladarHuespedCreate(103))
    cambiar(repo, 103, "LIMPIA")
    assert trasladar.ejecutar(7001, 5, TrasladarHuespedCreate(103)).data.habitacion_nueva == "103"


def test_fuera_de_servicio_no_recibe_traslados(repo) -> None:
    repo.crear_si_no_existe(Huesped(7001, "Laura", 301, 5, id_habitacion=102))
    cambiar(repo, 101, "FUERA_DE_SERVICIO")
    with pytest.raises(HabitacionNoDisponibleError, match="está FUERA_DE_SERVICIO"):
        TrasladarHuespedHabitacionUseCase(repo, lambda: AHORA).ejecutar(7001, 5, TrasladarHuespedCreate(101))
