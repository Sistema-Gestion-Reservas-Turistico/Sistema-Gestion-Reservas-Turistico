"""HU-60: recibos de los pagos aprobados del cliente, del más reciente al más
antiguo y paginados.

Una transacción es del cliente si su reserva es del cliente; así nadie ve los
recibos de otro usuario.
"""

from datetime import datetime

from app.domain.entities.transaccion_pago import TransaccionPago
from app.domain.exceptions.recibos_pago import (
    ParametroPaginacionRecibosInvalidoError,
    PersistenciaRecibosPagoError,
)
from app.domain.interfaces.pagos import TransaccionPagoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.models.recibos_pago import (
    MENSAJE_RECIBOS,
    MENSAJE_SIN_RECIBOS,
    PAGINA_POR_DEFECTO,
    TAMANO_POR_DEFECTO,
    ReciboPagoData,
    RecibosPagoData,
    RecibosPagoResponse,
)


class ConsultarRecibosPagoUseCase:
    def __init__(self, reservas: ReservaRepository, transacciones: TransaccionPagoRepository) -> None:
        self._reservas = reservas
        self._transacciones = transacciones

    def ejecutar(
        self, id_cliente: int, pagina: int | str | None = None, tamano: int | str | None = None
    ) -> RecibosPagoResponse:
        # 1. Paginación (400).
        pagina_validada = _entero_positivo(pagina, "pagina", PAGINA_POR_DEFECTO)
        tamano_validado = _entero_positivo(tamano, "tamano", TAMANO_POR_DEFECTO)

        # 2. Transacciones APROBADA de las reservas del cliente.
        try:
            ids_reserva = [r.id_reserva for r in self._reservas.listar_por_cliente(id_cliente)]
            aprobadas = self._transacciones.listar_aprobadas(ids_reserva) if ids_reserva else []
        except Exception as error:
            raise PersistenciaRecibosPagoError() from error

        # 3. Del más reciente al más antiguo; en empate, el último registrado primero.
        ordenadas = sorted(aprobadas, key=_clave_orden, reverse=True)
        inicio = (pagina_validada - 1) * tamano_validado
        recibos = [_recibo(t) for t in ordenadas[inicio:inicio + tamano_validado]]

        data = RecibosPagoData(pagina=pagina_validada, total=len(ordenadas), recibos=recibos)
        if not ordenadas:
            return RecibosPagoResponse(MENSAJE_SIN_RECIBOS, data, success=False)
        return RecibosPagoResponse(MENSAJE_RECIBOS, data)


def _clave_orden(transaccion: TransaccionPago) -> tuple[float, str]:
    fecha = transaccion.fecha_pago
    return (fecha.timestamp() if fecha else float("-inf"), transaccion.id_transaccion)


def _recibo(transaccion: TransaccionPago) -> ReciboPagoData:
    fecha: datetime | None = transaccion.fecha_pago
    return ReciboPagoData(
        # Una transacción aprobada antes de HU-60 no tiene número: se usa su id.
        numero_recibo=transaccion.numero_recibo or f"REC-{transaccion.id_transaccion}",
        id_transaccion=transaccion.id_transaccion,
        id_reserva=transaccion.id_reserva,
        fecha_pago=fecha.isoformat(timespec="seconds") if fecha else None,
        monto=transaccion.monto,
        metodo_pago=transaccion.metodo_pago,
    )


def _entero_positivo(valor: int | str | None, parametro: str, por_defecto: int) -> int:
    if valor is None:
        return por_defecto
    if isinstance(valor, str):
        texto = valor.strip()
        valor = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise ParametroPaginacionRecibosInvalidoError(parametro)
    return valor
