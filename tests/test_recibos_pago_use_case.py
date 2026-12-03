from datetime import datetime

import pytest

from app.domain.entities.reserva import Reserva
from app.domain.entities.transaccion_pago import (
    ESTADO_TX_APROBADA,
    ESTADO_TX_PENDIENTE,
    ESTADO_TX_RECHAZADA,
    TransaccionPago,
)
from app.domain.exceptions.recibos_pago import (
    ParametroPaginacionRecibosInvalidoError,
    PersistenciaRecibosPagoError,
)
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_transaccion_pago_repository import InMemoryTransaccionPagoRepository
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.consultar_recibos_pago import ConsultarRecibosPagoUseCase


CLIENTE = 1
OTRO = 2


def fecha(mes: int, dia: int, hora: int = 12, anio: int = 2026) -> datetime:
    return datetime(anio, mes, dia, hora, tzinfo=ZONA_HORARIA_COLOMBIA)


def tx(id_tx: str, id_reserva: int, estado=ESTADO_TX_APROBADA, cuando=None, numero=None, monto=100000) -> TransaccionPago:
    return TransaccionPago(
        id_tx, id_reserva, f"RES-{id_reserva}-1", monto, "PSE", estado,
        creada_en=cuando, actualizada_en=cuando, numero_recibo=numero,
    )


class Entorno:
    """Cliente 1: reservas 9001, 9002 y 9003. Cliente 2: reserva 9100."""

    def __init__(self) -> None:
        self.reservas = InMemoryReservaRepository()
        for id_reserva, cliente in ((9001, CLIENTE), (9002, CLIENTE), (9003, CLIENTE), (9100, OTRO)):
            self.reservas.crear_si_no_existe(Reserva(id_reserva, cliente, 301))
        self.transacciones = InMemoryTransaccionPagoRepository()
        for transaccion in (
            tx("TX-880012", 9001, cuando=fecha(10, 25, 20), numero="REC-2026-0002", monto=23205000),
            tx("TX-880010", 9002, cuando=fecha(9, 1), numero="REC-2026-0001"),
            tx("TX-880011", 9003, ESTADO_TX_RECHAZADA, cuando=fecha(10, 1)),
            tx("TX-880013", 9003, ESTADO_TX_PENDIENTE, cuando=fecha(11, 1)),
            tx("TX-880099", 9100, cuando=fecha(12, 1), numero="REC-2026-0003"),
        ):
            self.transacciones.crear_si_no_existe(transaccion)

    def consultar(self, cliente=CLIENTE, pagina=None, tamano=None):
        return ConsultarRecibosPagoUseCase(self.reservas, self.transacciones).ejecutar(cliente, pagina, tamano)


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


# ── Filtro de aprobadas y orden ─────────────────────────────────────────


def test_solo_aprobadas_del_cliente_y_mas_reciente_primero(entorno) -> None:
    respuesta = entorno.consultar()
    data = respuesta.data

    assert (respuesta.success, respuesta.mensaje) == (True, "Consulta de recibos exitosa")
    assert (data.pagina, data.total) == (1, 2)
    assert [r.id_transaccion for r in data.recibos] == ["TX-880012", "TX-880010"]
    primero = data.recibos[0]
    assert (primero.numero_recibo, primero.id_reserva, primero.fecha_pago, primero.monto, primero.metodo_pago) == (
        "REC-2026-0002", 9001, "2026-10-25T20:00:00-05:00", 23205000, "PSE",
    )


def test_otro_cliente_solo_ve_los_suyos(entorno) -> None:
    assert [r.id_transaccion for r in entorno.consultar(OTRO).data.recibos] == ["TX-880099"]


def test_cliente_sin_recibos(entorno) -> None:
    respuesta = entorno.consultar(cliente=77)
    assert (respuesta.success, respuesta.mensaje) == (False, "No existen recibos de pago para el cliente")
    assert (respuesta.data.pagina, respuesta.data.total, respuesta.data.recibos) == (1, 0, [])


def test_cliente_con_solo_pagos_rechazados_o_pendientes_no_tiene_recibos(entorno) -> None:
    entorno.reservas.crear_si_no_existe(Reserva(9200, 55, 301))
    entorno.transacciones.crear_si_no_existe(tx("TX-1", 9200, ESTADO_TX_RECHAZADA, cuando=fecha(1, 1)))
    assert entorno.consultar(cliente=55).data.total == 0


def test_empate_de_fecha_ordena_por_transaccion(entorno) -> None:
    entorno.transacciones.crear_si_no_existe(tx("TX-880014", 9003, cuando=fecha(10, 25, 20), numero="REC-2026-0004"))
    assert [r.id_transaccion for r in entorno.consultar().data.recibos][:2] == ["TX-880014", "TX-880012"]


def test_transaccion_sin_numero_usa_su_id(entorno) -> None:
    entorno.transacciones.crear_si_no_existe(tx("TX-1", 9003, cuando=fecha(12, 31)))
    assert entorno.consultar().data.recibos[0].numero_recibo == "REC-TX-1"


# ── Paginación ──────────────────────────────────────────────────────────


def test_paginacion(entorno) -> None:
    primera = entorno.consultar(pagina=1, tamano=1).data
    segunda = entorno.consultar(pagina="2", tamano="1").data
    fuera = entorno.consultar(pagina=3, tamano=1)

    assert ([r.id_transaccion for r in primera.recibos], primera.total) == (["TX-880012"], 2)
    assert (segunda.pagina, [r.id_transaccion for r in segunda.recibos]) == (2, ["TX-880010"])
    assert (fuera.success, fuera.data.total, fuera.data.recibos) == (True, 2, [])


def test_valores_por_defecto(entorno) -> None:
    for i in range(12):
        entorno.transacciones.crear_si_no_existe(tx(f"TX-9{i:02d}", 9003, cuando=fecha(1, i + 1)))
    data = entorno.consultar().data
    assert (data.pagina, data.total, len(data.recibos)) == (1, 14, 10)


@pytest.mark.parametrize("valor", [0, "0", "-1", "abc", "1.5", " ", True])
def test_pagina_invalida(entorno, valor) -> None:
    with pytest.raises(ParametroPaginacionRecibosInvalidoError, match="El parámetro pagina debe ser un entero mayor a 0"):
        entorno.consultar(pagina=valor)


@pytest.mark.parametrize("valor", [0, "x"])
def test_tamano_invalido(entorno, valor) -> None:
    with pytest.raises(ParametroPaginacionRecibosInvalidoError, match="El parámetro tamano debe ser un entero mayor a 0"):
        entorno.consultar(tamano=valor)


# ── Número de recibo al aprobar (HU-58) ─────────────────────────────────


def test_el_recibo_se_numera_al_aprobarse_y_reinicia_cada_anio() -> None:
    repositorio = InMemoryTransaccionPagoRepository()
    for id_tx in ("TX-1", "TX-2", "TX-3", "TX-4"):
        repositorio.crear_si_no_existe(tx(id_tx, 9001, ESTADO_TX_PENDIENTE))

    a, _ = repositorio.aplicar_resultado("TX-1", ESTADO_TX_APROBADA, fecha(10, 25))
    r, _ = repositorio.aplicar_resultado("TX-2", ESTADO_TX_RECHAZADA, fecha(10, 26))
    b, _ = repositorio.aplicar_resultado("TX-3", ESTADO_TX_APROBADA, fecha(11, 1))
    c, _ = repositorio.aplicar_resultado("TX-4", ESTADO_TX_APROBADA, fecha(1, 2, anio=2027))

    assert (a.numero_recibo, r.numero_recibo, b.numero_recibo, c.numero_recibo) == (
        "REC-2026-0001", None, "REC-2026-0002", "REC-2027-0001",
    )
    repetido, cambio = repositorio.aplicar_resultado("TX-1", ESTADO_TX_APROBADA, fecha(12, 1))
    assert (cambio, repetido.numero_recibo, repetido.fecha_pago) == (False, "REC-2026-0001", fecha(10, 25))


# ── Falla de base de datos ──────────────────────────────────────────────


def test_falla_al_leer_reservas(entorno) -> None:
    class Caido(InMemoryReservaRepository):
        def listar_por_cliente(self, id_cliente):
            raise ConnectionError("BD no disponible")

    entorno.reservas = Caido()
    with pytest.raises(PersistenciaRecibosPagoError, match="No fue posible consultar los recibos de pago"):
        entorno.consultar()


def test_falla_al_leer_transacciones(entorno) -> None:
    class Caido(InMemoryTransaccionPagoRepository):
        def listar_aprobadas(self, ids_reserva):
            raise ConnectionError("BD no disponible")

    entorno.transacciones = Caido()
    with pytest.raises(PersistenciaRecibosPagoError):
        entorno.consultar()
