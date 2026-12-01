"""HU-57: el cliente elige el método con el que pagará su reserva.

El método guardado es el que usa HU-58 para armar la solicitud a la pasarela.
"""

from app.domain.exceptions.reserva import (
    DatosMetodoPagoInvalidosError,
    MetodoPagoNoDisponibleError,
    PersistenciaMetodoPagoError,
    ReservaNoEditableError,
    ReservaNoEncontradaError,
)
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository
from app.domain.models.metodo_pago_reserva import (
    MENSAJE_METODO_PAGO_SELECCIONADO,
    MetodoPagoReservaData,
    MetodoPagoReservaResponse,
    SeleccionarMetodoPagoCreate,
)
from app.domain.models.parametros_pagos import METODO_PAGO


class SeleccionarMetodoPagoUseCase:
    def __init__(
        self, reservas: ReservaRepository, valores: ValoresCategoriaRepository
    ) -> None:
        self._reservas = reservas
        self._valores = valores

    def ejecutar(
        self,
        id_reserva: int | str,
        id_cliente: int,
        datos: SeleccionarMetodoPagoCreate,
    ) -> MetodoPagoReservaResponse:
        # 1. Formato de la solicitud (400).
        id_validado = _validar_id_reserva(id_reserva)
        codigo_pedido = _validar_metodo(datos.metodo_pago)

        # 2. Reserva del cliente (404) y PENDIENTE_PAGO (409).
        try:
            reserva = self._reservas.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaMetodoPagoError() from error
        # Una reserva ajena responde igual que una inexistente: no se revela.
        if reserva is None or not reserva.pertenece_a(id_cliente):
            raise ReservaNoEncontradaError()
        if not reserva.admite_cambio_de_metodo_pago:
            raise ReservaNoEditableError()

        # 3. Método activo en METODO_PAGO (HU-03) (400).
        try:
            activos = {
                valor.codigo.casefold(): valor
                for valor in self._valores.listar_activos(METODO_PAGO)
            }
        except Exception as error:
            raise PersistenciaMetodoPagoError() from error
        metodo = activos.get(codigo_pedido.casefold())
        if metodo is None:
            raise MetodoPagoNoDisponibleError()

        # 4. Registro (puede repetirse para cambiar de método).
        try:
            actualizada = self._reservas.actualizar_metodo_pago(id_validado, metodo.codigo)
        except (ReservaNoEncontradaError, ReservaNoEditableError):
            raise  # se pagó o canceló mientras tanto
        except Exception as error:
            raise PersistenciaMetodoPagoError() from error

        return MetodoPagoReservaResponse(
            mensaje=MENSAJE_METODO_PAGO_SELECCIONADO,
            data=MetodoPagoReservaData(
                id_reserva=actualizada.id_reserva,
                metodo_pago=metodo.codigo,
                nombre=metodo.nombre,
                estado_reserva=actualizada.estado_reserva,
            ),
        )


def _validar_id_reserva(id_reserva: int | str) -> int:
    if isinstance(id_reserva, str):
        texto = id_reserva.strip()
        id_reserva = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_reserva, bool) or not isinstance(id_reserva, int) or id_reserva <= 0:
        raise DatosMetodoPagoInvalidosError("El identificador de la reserva no es válido")
    return id_reserva


def _validar_metodo(metodo_pago: str | None) -> str:
    if not isinstance(metodo_pago, str) or not metodo_pago.strip():
        raise DatosMetodoPagoInvalidosError("Debe indicar el método de pago")
    return metodo_pago.strip()
