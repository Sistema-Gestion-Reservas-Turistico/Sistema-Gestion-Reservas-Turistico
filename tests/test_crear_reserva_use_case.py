from datetime import date, datetime, timedelta

import pytest

from app.domain.entities.paquete_turistico import ESTADO_BORRADOR, ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import ESTADO_CANCELADA, ESTADO_PAGADA, Pasajero, Reserva
from app.domain.entities.restricciones_categoria import RestriccionesCategoria
from app.domain.exceptions.reserva import (
    CuposInsuficientesError,
    DatosReservaInvalidosError,
    PaqueteIniciadoError,
    PaquetePublicadoNoEncontradoError,
    PersistenciaReservaError,
)
from app.domain.models.reserva import CrearReservaCreate
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_restricciones_categoria_repository import (
    InMemoryRestriccionesCategoriaRepository,
)
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.crear_reserva import CrearReservaUseCase


CLIENTE = 1
AHORA = datetime(2026, 10, 25, 21, 0, tzinfo=ZONA_HORARIA_COLOMBIA)
ADULTO = {"documento": "1094123456", "nombre": "Laura Gómez", "fecha_nacimiento": "1990-05-14"}
OTRO_ADULTO = {"documento": "1094654321", "nombre": "Andrés Gómez", "fecha_nacimiento": "1988-11-02"}


def paquete(id_paquete=301, cupo=20, estado=ESTADO_PUBLICADO, categoria="AVENTURA", inicio=date(2027, 2, 5)):
    return PaqueteTuristico(
        id_paquete, "Aventura en el Eje Cafetero", "d", 15, categoria, "MEDIO",
        inicio, inicio + timedelta(days=3), cupo, "", estado,
    )


class Repos:
    def __init__(self) -> None:
        self.paquetes = InMemoryPaqueteTuristicoRepository()
        for p in (paquete(), paquete(302, cupo=3), paquete(303, estado=ESTADO_BORRADOR),
                  paquete(304, categoria="CULTURAL"), paquete(305, inicio=date(2026, 10, 25))):
            self.paquetes.crear_si_no_existe(p)
        self.restricciones = InMemoryRestriccionesCategoriaRepository()
        self.restricciones.guardar_si_no_existe(RestriccionesCategoria("AVENTURA", edad_minima=12))
        self.reservas = InMemoryReservaRepository()

    def crear(self, id_paquete=301, num_viajeros=2, pasajeros=None, ahora=AHORA, minutos=30):
        pasajeros = [ADULTO, OTRO_ADULTO] if pasajeros is None else pasajeros
        caso = CrearReservaUseCase(self.paquetes, self.restricciones, self.reservas, minutos, lambda: ahora)
        return caso.ejecutar(CLIENTE, CrearReservaCreate(id_paquete, num_viajeros, pasajeros))


@pytest.fixture
def repos() -> Repos:
    return Repos()


# ── Reserva y retención ─────────────────────────────────────────────────


def test_crea_en_pendiente_pago_y_retiene_30_minutos(repos) -> None:
    respuesta = repos.crear()
    data = respuesta.data
    assert respuesta.mensaje == "Reserva creada exitosamente. Cupo retenido mientras se completa el pago"
    assert (data.id_reserva, data.id_paquete, data.nombre_paquete, data.num_viajeros) == (9001, 301, "Aventura en el Eje Cafetero", 2)
    assert (data.fecha_inicio, data.fecha_fin, data.estado) == ("2027-02-05", "2027-02-08", "PENDIENTE_PAGO")
    assert data.cupo_retenido_hasta == "2026-10-25T21:30:00-05:00"
    guardada = repos.reservas.obtener_por_id(9001)
    assert (guardada.id_cliente, len(guardada.pasajeros), guardada.pasajeros[0].documento) == (CLIENTE, 2, "1094123456")


def test_ids_siguen_a_las_reservas_existentes(repos) -> None:
    repos.reservas.crear_si_no_existe(Reserva(9003, 9, 301, estado_reserva=ESTADO_CANCELADA))
    assert repos.crear().data.id_reserva == 9004


# ── Cupos: retención y liberación ───────────────────────────────────────


def test_cupos_insuficientes(repos) -> None:
    repos.crear(302, 2)
    with pytest.raises(CuposInsuficientesError, match="El paquete no tiene cupos suficientes para el número de viajeros"):
        repos.crear(302, 2, [ADULTO, OTRO_ADULTO])
    assert repos.crear(302, 1, [ADULTO]).data.num_viajeros == 1


def test_cupo_vencido_se_libera(repos) -> None:
    repos.crear(302, 3, [ADULTO, OTRO_ADULTO, {**ADULTO, "documento": "X1"}])
    with pytest.raises(CuposInsuficientesError):
        repos.crear(302, 1, [ADULTO], ahora=AHORA + timedelta(minutes=30))
    assert repos.crear(302, 1, [ADULTO], ahora=AHORA + timedelta(minutes=31)).data.estado == "PENDIENTE_PAGO"


def test_reserva_pagada_ocupa_y_cancelada_no(repos) -> None:
    repos.reservas.crear_si_no_existe(Reserva(9001, 9, 302, cantidad_personas=2, estado_reserva=ESTADO_PAGADA,
                                              cupo_retenido_hasta=AHORA - timedelta(days=1)))
    repos.reservas.crear_si_no_existe(Reserva(9002, 9, 302, cantidad_personas=3, estado_reserva=ESTADO_CANCELADA))
    repos.crear(302, 1, [ADULTO])
    with pytest.raises(CuposInsuficientesError):
        repos.crear(302, 1, [OTRO_ADULTO])


def test_ocupa_cupo_en() -> None:
    reserva = Reserva(1, 1, 301, cupo_retenido_hasta=AHORA)
    assert reserva.ocupa_cupo_en(AHORA) and not reserva.ocupa_cupo_en(AHORA + timedelta(seconds=1))
    assert Reserva(2, 1, 301).ocupa_cupo_en(AHORA + timedelta(days=999))  # demo sin plazo


# ── Coincidencia entre viajeros y pasajeros ─────────────────────────────


@pytest.mark.parametrize(
    ("num_viajeros", "pasajeros"),
    [(2, [ADULTO]), (1, [ADULTO, OTRO_ADULTO]), (2, []), (2, "Laura")],
)
def test_pasajeros_incompletos(repos, num_viajeros, pasajeros) -> None:
    with pytest.raises(DatosReservaInvalidosError, match="Debe registrar los datos de cada pasajero"):
        repos.crear(num_viajeros=num_viajeros, pasajeros=pasajeros)


@pytest.mark.parametrize(
    ("pasajero", "mensaje"),
    [
        ({**OTRO_ADULTO, "documento": " "}, "Debe indicar el documento del pasajero 2"),
        ({**OTRO_ADULTO, "documento": "10.94"}, "El documento del pasajero 2 debe tener solo letras"),
        ({**OTRO_ADULTO, "nombre": None}, "Debe indicar el nombre del pasajero 2"),
        ({**OTRO_ADULTO, "fecha_nacimiento": None}, "Debe indicar la fecha de nacimiento del pasajero 2"),
        ({**OTRO_ADULTO, "fecha_nacimiento": "02/11/1988"}, "La fecha_nacimiento del pasajero 2 debe tener el formato YYYY-MM-DD"),
        ({**OTRO_ADULTO, "fecha_nacimiento": "2027-01-01"}, "no puede ser posterior a la fecha actual"),
        ({**OTRO_ADULTO, "documento": "1094123456"}, "El documento 1094123456 está repetido en la reserva"),
    ],
)
def test_datos_de_pasajero_invalidos(repos, pasajero, mensaje) -> None:
    with pytest.raises(DatosReservaInvalidosError, match=mensaje):
        repos.crear(pasajeros=[ADULTO, pasajero])


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_paquete": None}, "Debe indicar el paquete"),
        ({"num_viajeros": None}, "Debe indicar el número de viajeros"),
        ({"num_viajeros": 0}, "El número de viajeros debe ser un entero mayor a 0"),
    ],
)
def test_paquete_y_viajeros_invalidos(repos, cambios, mensaje) -> None:
    with pytest.raises(DatosReservaInvalidosError, match=mensaje):
        repos.crear(**cambios)


# ── Edad mínima (HU-55) ─────────────────────────────────────────────────


def test_edad_minima_a_la_fecha_de_inicio(repos) -> None:
    # Cumple 12 el 2027-02-05 (inicio del viaje): sí puede.
    repos.crear(num_viajeros=1, pasajeros=[{**ADULTO, "fecha_nacimiento": "2015-02-05"}])
    with pytest.raises(DatosReservaInvalidosError, match="El pasajero 2 no cumple la edad mínima de 12 años para la categoría AVENTURA"):
        repos.crear(pasajeros=[OTRO_ADULTO, {**ADULTO, "fecha_nacimiento": "2015-02-06"}])


def test_categoria_sin_edad_minima(repos) -> None:
    assert repos.crear(304, 1, [{**ADULTO, "fecha_nacimiento": "2024-01-01"}]).data.id_paquete == 304


def test_edad_de_pasajero() -> None:
    p = Pasajero("1", "x", date(2000, 2, 29))
    assert (p.edad_en(date(2027, 2, 28)), p.edad_en(date(2027, 3, 1))) == (26, 27)


# ── Paquete ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize("id_paquete", [9999, 303])
def test_paquete_inexistente_o_no_publicado(repos, id_paquete) -> None:
    with pytest.raises(PaquetePublicadoNoEncontradoError, match="No existe un paquete publicado"):
        repos.crear(id_paquete)


def test_paquete_que_ya_inicio(repos) -> None:
    with pytest.raises(PaqueteIniciadoError):
        repos.crear(305)


def test_falla_de_base_de_datos(repos) -> None:
    class Caido(InMemoryReservaRepository):
        def crear_con_cupo(self, reserva, cupo_maximo, ahora):
            raise ConnectionError("BD no disponible")

    repos.reservas = Caido()
    with pytest.raises(PersistenciaReservaError, match="No fue posible crear la reserva"):
        repos.crear()
