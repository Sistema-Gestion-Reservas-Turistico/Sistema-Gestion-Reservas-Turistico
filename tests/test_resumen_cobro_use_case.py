from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.entities.costeo_paquete import CosteoPaquete
from app.domain.entities.paquete_turistico import ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.entities.reserva import ESTADO_PAGADA, Reserva
from app.domain.entities.tarifas_paquete import TarifasPaquete
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.pagos import PrecioNoDisponibleError
from app.domain.exceptions.reserva import ReservaNoEncontradaError
from app.domain.exceptions.resumen_cobro import (
    IdentificadorReservaCobroInvalidoError,
    PersistenciaResumenCobroError,
)
from app.repositories.adapters.costeo_total_interno import CosteoTotalInterno
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import InMemoryAsignacionAlojamientoRepository
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_reserva_repository import InMemoryReservaRepository
from app.repositories.adapters.in_memory_tarifa_transporte_repository import InMemoryTarifaTransporteRepository
from app.repositories.adapters.in_memory_tarifas_paquete_repository import InMemoryTarifasPaqueteRepository
from app.repositories.adapters.in_memory_vinculo_transporte_repository import InMemoryVinculoTransporteRepository
from app.services.use_cases.calcular_costeo_paquete import CalculadoraCosteoPaquete
from app.services.use_cases.consultar_resumen_cobro import ConsultarResumenCobroUseCase


CLIENTE = 1
INICIO, FIN = date(2027, 2, 5), date(2027, 2, 8)


def paquete(id_paquete: int) -> PaqueteTuristico:
    return PaqueteTuristico(
        id_paquete, "Aventura en el Eje Cafetero", "d", 15, "AVENTURA", "MEDIO", INICIO, FIN, 20, "", ESTADO_PUBLICADO,
    )


class Entorno:
    """301: tarifas NEW-07 del ejemplo. 302: tarifas de referencia. 303: sin componentes."""

    def __init__(self) -> None:
        self.paquetes = InMemoryPaqueteTuristicoRepository()
        for id_paquete in (301, 302, 303):
            self.paquetes.crear_si_no_existe(paquete(id_paquete))
        vinculos = InMemoryVinculoTransporteRepository()
        vinculos.crear(VinculoTransporte(0, 301, 44, 1, INICIO, FIN))
        vinculos.crear(VinculoTransporte(0, 302, 44, 2, INICIO, FIN))
        asignaciones = InMemoryAsignacionAlojamientoRepository()
        asignaciones.crear(AsignacionAlojamiento(0, 301, 27, "DOBLE", 5, INICIO, FIN), 20)
        asignaciones.crear(AsignacionAlojamiento(0, 302, 27, "DOBLE", 2, INICIO, FIN), 20)
        alojamientos = InMemoryAlojamientoRepository()
        alojamientos.crear_si_no_existe(Alojamiento(27, "Hotel", "Calle", 63001, (HabitacionAlojamiento("DOBLE", 20, 2, 180000.5),)))
        tarifas_transporte = InMemoryTarifaTransporteRepository()
        tarifas_transporte.definir_tarifa_dia(2, Decimal("280000"))
        tarifas_paquete = InMemoryTarifasPaqueteRepository()
        tarifas_paquete.guardar(TarifasPaquete(301, Decimal("4500000"), Decimal("12000000"), Decimal("3000000")))
        self.calculadora = CalculadoraCosteoPaquete(
            vinculos, asignaciones, alojamientos, tarifas_transporte, Decimal("0.19"), tarifas_paquete
        )
        self.reservas = InMemoryReservaRepository()
        self.reservas.crear_si_no_existe(Reserva(9001, CLIENTE, 301, cantidad_personas=2))
        self.reservas.crear_si_no_existe(Reserva(9002, CLIENTE, 301, estado_reserva=ESTADO_PAGADA))
        self.reservas.crear_si_no_existe(Reserva(9003, CLIENTE, 302))
        self.reservas.crear_si_no_existe(Reserva(9004, CLIENTE, 303))
        self.reservas.crear_si_no_existe(Reserva(9100, 77, 301))

    def consultar(self, id_reserva=9001, cliente=CLIENTE):
        costeo = CosteoTotalInterno(self.paquetes, self.calculadora)
        return ConsultarResumenCobroUseCase(self.reservas, self.paquetes, costeo).ejecutar(id_reserva, cliente)


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


# ── Suma de subtotal, impuestos y total ─────────────────────────────────


def test_resumen_con_los_valores_del_ejemplo(entorno) -> None:
    respuesta = entorno.consultar()
    data = respuesta.data
    assert respuesta.mensaje == "Consulta del resumen de cobro exitosa"
    assert (data.id_reserva, data.id_paquete, data.nombre_paquete, data.estado_reserva) == (
        9001, 301, "Aventura en el Eje Cafetero", "PENDIENTE_PAGO",
    )
    assert (data.desglose.costo_transporte, data.desglose.costo_alojamiento, data.desglose.costo_alimentacion) == (
        4500000, 12000000, 3000000,
    )
    assert (data.subtotal, data.impuestos, data.total, data.moneda) == (19500000, 3705000, 23205000, "COP")


def test_reserva_pagada_se_resume_igual(entorno) -> None:
    data = entorno.consultar(9002).data
    assert (data.estado_reserva, data.total) == ("PAGADA", 23205000)


def test_con_tarifas_de_referencia_y_redondeo_a_pesos(entorno) -> None:
    # Transporte 280.000 x 4 días; alojamiento 180.000,5 x 2 habitaciones x 3 noches.
    data = entorno.consultar(9003).data
    assert (data.desglose.costo_transporte, data.desglose.costo_alojamiento, data.desglose.costo_alimentacion) == (
        1120000, 1080003, 0,
    )
    assert data.subtotal == 1120000 + 1080003
    assert data.total == data.subtotal + data.impuestos


def test_montos_en_pesos_cuadran_siempre() -> None:
    montos = CosteoPaquete(Decimal("0.5"), Decimal("0.5"), Decimal("0.5"), Decimal("0.19")).en_pesos()
    assert montos.subtotal == montos.costo_transporte + montos.costo_alojamiento + montos.costo_alimentacion
    assert montos.total == montos.subtotal + montos.impuestos


def test_el_total_es_el_monto_que_cobra_hu58(entorno) -> None:
    costeo = CosteoTotalInterno(entorno.paquetes, entorno.calculadora)
    assert costeo.monto_reserva(entorno.reservas.obtener_por_id(9001)) == entorno.consultar().data.total


# ── Errores ─────────────────────────────────────────────────────────────


@pytest.mark.parametrize(("id_reserva", "cliente"), [(9999, CLIENTE), (9100, CLIENTE)])
def test_reserva_inexistente_o_ajena(entorno, id_reserva, cliente) -> None:
    with pytest.raises(ReservaNoEncontradaError, match="No existe una reserva del cliente con el identificador indicado"):
        entorno.consultar(id_reserva, cliente)


@pytest.mark.parametrize("id_reserva", ["abc", "0", "-1", "9.5"])
def test_id_invalido(entorno, id_reserva) -> None:
    with pytest.raises(IdentificadorReservaCobroInvalidoError, match="El identificador de la reserva no es válido"):
        entorno.consultar(id_reserva)


def test_paquete_sin_costos(entorno) -> None:
    with pytest.raises(PrecioNoDisponibleError, match="El paquete de la reserva no tiene costos definidos"):
        entorno.consultar(9004)


def test_falla_de_base_de_datos(entorno) -> None:
    class Caido(InMemoryReservaRepository):
        def obtener_por_id(self, id_reserva):
            raise ConnectionError("BD no disponible")

    entorno.reservas = Caido()
    with pytest.raises(PersistenciaResumenCobroError, match="No fue posible consultar el resumen de cobro"):
        entorno.consultar()
