"""Dependencias de HU-58 y HU-59: transacciones, API_INT_CosteoTotal,
API_Payment_Wompi (simulada) y API_INT_NotificaReserva."""

from functools import lru_cache

from fastapi import Depends

from app.api.dependencies.alojamientos import obtener_repositorio_alojamientos
from app.api.dependencies.paquetes import (
    obtener_repositorio_asignaciones_alojamiento,
    obtener_repositorio_paquetes,
    obtener_repositorio_tarifas_paquete,
    obtener_repositorio_tarifas_transporte,
    obtener_repositorio_vinculos_transporte,
    obtener_tasa_impuesto_paquetes,
)
from app.api.dependencies.reservas import obtener_repositorio_reservas
from app.api.dependencies.usuarios import obtener_repositorio_usuarios
from app.config import (
    MINUTOS_RETENCION_CUPO,
    SEGUNDOS_TIMEOUT_TWILIO,
    TWILIO_ACCOUNT_SID,
    TWILIO_AUTH_TOKEN,
    TWILIO_NUMERO_ORIGEN,
    WOMPI_EVENTS_SECRET,
)
from app.domain.interfaces.sms import ProveedorSms
from app.repositories.adapters.twilio_sms import SmsSimulado, TwilioSms
from app.domain.interfaces.pagos import (
    CosteoTotalService,
    NotificacionReservaService,
    PasarelaPagos,
    TransaccionPagoRepository,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import AsignacionAlojamientoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas import TarifaTransporteRepository
from app.domain.interfaces.tarifas_paquete import TarifasPaqueteRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.repositories.adapters.costeo_total_interno import CosteoTotalInterno
from app.repositories.adapters.in_memory_transaccion_pago_repository import (
    InMemoryTransaccionPagoRepository,
)
from app.repositories.adapters.notificacion_reserva_interna import NotificacionReservaInterna
from app.repositories.adapters.pasarela_wompi_simulada import PasarelaWompiSimulada
from app.services.use_cases.calcular_costeo_paquete import CalculadoraCosteoPaquete
from app.services.use_cases.cargar_pagos_demostracion import (
    CargarPagosDemostracion,
    CargarTarifasPaqueteDemostracion,
)
from app.services.use_cases.confirmar_pago_webhook import ConfirmarPagoWebhookUseCase
from app.services.use_cases.consultar_estado_transaccion import ConsultarEstadoTransaccionUseCase
from app.services.use_cases.consultar_recibos_pago import ConsultarRecibosPagoUseCase
from app.services.use_cases.consultar_resumen_cobro import ConsultarResumenCobroUseCase
from app.services.use_cases.procesar_pago import ProcesarPagoUseCase


@lru_cache
def obtener_repositorio_transacciones() -> InMemoryTransaccionPagoRepository:
    return InMemoryTransaccionPagoRepository()


@lru_cache
def obtener_pasarela_pagos() -> PasarelaWompiSimulada:
    """API_Payment_Wompi: sandbox local hasta configurar TEC-06."""
    return PasarelaWompiSimulada()


@lru_cache
def obtener_proveedor_sms() -> ProveedorSms:
    """API_Twilio_SMS (TEC-07); sin credenciales se usa el envío simulado."""
    if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN and TWILIO_NUMERO_ORIGEN:
        return TwilioSms(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_NUMERO_ORIGEN, SEGUNDOS_TIMEOUT_TWILIO)
    return SmsSimulado()


@lru_cache
def obtener_notificacion_reserva() -> NotificacionReservaInterna:
    """API_INT_NotificaReserva: QR del pago aprobado y alerta del rechazado (HU-56)."""
    return NotificacionReservaInterna(obtener_repositorio_usuarios(), obtener_proveedor_sms())


def obtener_calculadora_costeo(
    vinculos: VinculoTransporteRepository = Depends(obtener_repositorio_vinculos_transporte),
    asignaciones: AsignacionAlojamientoRepository = Depends(obtener_repositorio_asignaciones_alojamiento),
    alojamientos: AlojamientoRepository = Depends(obtener_repositorio_alojamientos),
    tarifas: TarifaTransporteRepository = Depends(obtener_repositorio_tarifas_transporte),
    tasa=Depends(obtener_tasa_impuesto_paquetes),
    tarifas_paquete: TarifasPaqueteRepository = Depends(obtener_repositorio_tarifas_paquete),
) -> CalculadoraCosteoPaquete:
    """El mismo cálculo de HU-50."""
    return CalculadoraCosteoPaquete(vinculos, asignaciones, alojamientos, tarifas, tasa, tarifas_paquete)


def obtener_costeo_total(
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    calculadora: CalculadoraCosteoPaquete = Depends(obtener_calculadora_costeo),
) -> CosteoTotalService:
    """API_INT_CosteoTotal (HU-58 y HU-59)."""
    return CosteoTotalInterno(paquetes, calculadora)


def obtener_caso_procesar_pago(
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    transacciones: TransaccionPagoRepository = Depends(obtener_repositorio_transacciones),
    costeo: CosteoTotalService = Depends(obtener_costeo_total),
    pasarela: PasarelaPagos = Depends(obtener_pasarela_pagos),
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
) -> ProcesarPagoUseCase:
    return ProcesarPagoUseCase(
        reservas, transacciones, costeo, pasarela, paquetes=paquetes, minutos_retencion=MINUTOS_RETENCION_CUPO
    )


def obtener_caso_confirmar_pago(
    transacciones: TransaccionPagoRepository = Depends(obtener_repositorio_transacciones),
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    notificador: NotificacionReservaService = Depends(obtener_notificacion_reserva),
) -> ConfirmarPagoWebhookUseCase:
    return ConfirmarPagoWebhookUseCase(transacciones, reservas, notificador, WOMPI_EVENTS_SECRET)


def obtener_caso_resumen_cobro(
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    paquetes: PaqueteTuristicoRepository = Depends(obtener_repositorio_paquetes),
    costeo: CosteoTotalService = Depends(obtener_costeo_total),
) -> ConsultarResumenCobroUseCase:
    """HU-59."""
    return ConsultarResumenCobroUseCase(reservas, paquetes, costeo)


def obtener_caso_recibos_pago(
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
    transacciones: TransaccionPagoRepository = Depends(obtener_repositorio_transacciones),
) -> ConsultarRecibosPagoUseCase:
    """HU-60."""
    return ConsultarRecibosPagoUseCase(reservas, transacciones)


def obtener_caso_estado_transaccion(
    transacciones: TransaccionPagoRepository = Depends(obtener_repositorio_transacciones),
    reservas: ReservaRepository = Depends(obtener_repositorio_reservas),
) -> ConsultarEstadoTransaccionUseCase:
    """HU-56."""
    return ConsultarEstadoTransaccionUseCase(transacciones, reservas)


def obtener_caso_cargar_pagos_demostracion() -> CargarPagosDemostracion:
    calculadora = CalculadoraCosteoPaquete(
        obtener_repositorio_vinculos_transporte(),
        obtener_repositorio_asignaciones_alojamiento(),
        obtener_repositorio_alojamientos(),
        obtener_repositorio_tarifas_transporte(),
        obtener_tasa_impuesto_paquetes(),
        obtener_repositorio_tarifas_paquete(),
    )
    return CargarPagosDemostracion(
        obtener_repositorio_transacciones(),
        obtener_repositorio_reservas(),
        CosteoTotalInterno(obtener_repositorio_paquetes(), calculadora),
        obtener_repositorio_paquetes(),
    )


def obtener_caso_cargar_tarifas_paquete_demostracion() -> CargarTarifasPaqueteDemostracion:
    return CargarTarifasPaqueteDemostracion(obtener_repositorio_tarifas_paquete())
