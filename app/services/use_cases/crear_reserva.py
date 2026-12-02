"""NEW-05: el cliente reserva un paquete publicado para sus pasajeros; la
reserva queda en PENDIENTE_PAGO y retiene los cupos por un tiempo limitado."""

import re
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

from app.domain.entities.reserva import ESTADO_PENDIENTE_PAGO, Pasajero, Reserva
from app.domain.exceptions.reserva import (
    CuposInsuficientesError,
    DatosReservaInvalidosError,
    PaqueteIniciadoError,
    PaquetePublicadoNoEncontradoError,
    PersistenciaReservaError,
)
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.restricciones_categoria import RestriccionesCategoriaRepository
from app.domain.models.reserva import (
    MENSAJE_RESERVA_CREADA,
    CrearReservaCreate,
    ReservaCreadaData,
    ReservaCreadaResponse,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


MENSAJE_PASAJEROS_INCOMPLETOS = "Debe registrar los datos de cada pasajero"
LONGITUD_MAXIMA_DOCUMENTO = 20
LONGITUD_MAXIMA_NOMBRE = 100
_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_FORMATO_DOCUMENTO = re.compile(r"^[A-Za-z0-9-]+$")


class CrearReservaUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        restricciones: RestriccionesCategoriaRepository,
        reservas: ReservaRepository,
        minutos_retencion: int,
        ahora: Callable[[], datetime] = ahora_en_colombia,
    ) -> None:
        self._paquetes = paquetes
        self._restricciones = restricciones
        self._reservas = reservas
        self._minutos_retencion = minutos_retencion
        self._ahora = ahora

    def ejecutar(self, id_cliente: int, datos: CrearReservaCreate) -> ReservaCreadaResponse:
        ahora = self._ahora()
        # 1. Formato (400).
        id_paquete = _entero_positivo(
            datos.id_paquete, "Debe indicar el paquete", "El identificador del paquete debe ser un entero positivo"
        )
        num_viajeros = _entero_positivo(
            datos.num_viajeros,
            "Debe indicar el número de viajeros",
            "El número de viajeros debe ser un entero mayor a 0",
        )
        pasajeros = _validar_pasajeros(datos.pasajeros, num_viajeros, ahora.date())

        try:
            # 2. Paquete PUBLICADO (404) que aún no inicia (409).
            paquete = self._paquetes.obtener_por_id(id_paquete)
            if paquete is None or not paquete.visible_para_clientes:
                raise PaquetePublicadoNoEncontradoError()
            if paquete.fecha_inicio <= ahora.date():
                raise PaqueteIniciadoError()

            # 3. Edad mínima de la categoría (HU-55), a la fecha de inicio del viaje (400).
            restricciones = self._restricciones.obtener(paquete.categoria)
            edad_minima = restricciones.edad_minima if restricciones else None
            if edad_minima is not None:
                for numero, pasajero in enumerate(pasajeros, start=1):
                    if pasajero.edad_en(paquete.fecha_inicio) < edad_minima:
                        raise DatosReservaInvalidosError(
                            f"El pasajero {numero} no cumple la edad mínima de {edad_minima} años "
                            f"para la categoría {paquete.categoria}"
                        )

            # 4. Cupos (409) y registro con retención, en un solo paso.
            reserva = self._reservas.crear_con_cupo(
                Reserva(
                    id_reserva=0,
                    id_cliente=id_cliente,
                    id_paquete=id_paquete,
                    cantidad_personas=num_viajeros,
                    estado_reserva=ESTADO_PENDIENTE_PAGO,
                    pasajeros=pasajeros,
                    cupo_retenido_hasta=ahora + timedelta(minutes=self._minutos_retencion),
                ),
                paquete.cupo_maximo,
                ahora,
            )
        except (
            PaquetePublicadoNoEncontradoError,
            PaqueteIniciadoError,
            DatosReservaInvalidosError,
            CuposInsuficientesError,
        ):
            raise
        except Exception as error:
            raise PersistenciaReservaError() from error

        return ReservaCreadaResponse(
            mensaje=MENSAJE_RESERVA_CREADA,
            data=ReservaCreadaData(
                id_reserva=reserva.id_reserva,
                id_paquete=paquete.id_paquete,
                nombre_paquete=paquete.nombre,
                num_viajeros=reserva.cantidad_personas,
                fecha_inicio=paquete.fecha_inicio.isoformat(),
                fecha_fin=paquete.fecha_fin.isoformat(),
                estado=reserva.estado_reserva,
                cupo_retenido_hasta=reserva.cupo_retenido_hasta.isoformat(timespec="seconds"),
            ),
        )


def _entero_positivo(valor: Any, mensaje_falta: str, mensaje_invalido: str) -> int:
    if valor is None:
        raise DatosReservaInvalidosError(mensaje_falta)
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise DatosReservaInvalidosError(mensaje_invalido)
    return valor


def _validar_pasajeros(pasajeros: Any, num_viajeros: int, hoy: date) -> tuple[Pasajero, ...]:
    if not isinstance(pasajeros, list) or len(pasajeros) != num_viajeros:
        raise DatosReservaInvalidosError(MENSAJE_PASAJEROS_INCOMPLETOS)
    validados: list[Pasajero] = []
    documentos: set[str] = set()
    for numero, datos in enumerate(pasajeros, start=1):
        datos = datos if isinstance(datos, dict) else {}
        documento = _texto(datos.get("documento"), f"Debe indicar el documento del pasajero {numero}")
        if len(documento) > LONGITUD_MAXIMA_DOCUMENTO or not _FORMATO_DOCUMENTO.match(documento):
            raise DatosReservaInvalidosError(
                f"El documento del pasajero {numero} debe tener solo letras, números o guiones "
                f"(máximo {LONGITUD_MAXIMA_DOCUMENTO} caracteres)"
            )
        if documento.upper() in documentos:
            raise DatosReservaInvalidosError(f"El documento {documento} está repetido en la reserva")
        documentos.add(documento.upper())
        nombre = _texto(datos.get("nombre"), f"Debe indicar el nombre del pasajero {numero}")
        if len(nombre) > LONGITUD_MAXIMA_NOMBRE:
            raise DatosReservaInvalidosError(
                f"El nombre del pasajero {numero} no puede superar {LONGITUD_MAXIMA_NOMBRE} caracteres"
            )
        nacimiento = _fecha_nacimiento(datos.get("fecha_nacimiento"), numero, hoy)
        validados.append(Pasajero(documento, nombre, nacimiento))
    return tuple(validados)


def _texto(valor: Any, mensaje: str) -> str:
    texto = " ".join(valor.split()) if isinstance(valor, str) else ""
    if not texto:
        raise DatosReservaInvalidosError(mensaje)
    return texto


def _fecha_nacimiento(valor: Any, numero: int, hoy: date) -> date:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        raise DatosReservaInvalidosError(f"Debe indicar la fecha de nacimiento del pasajero {numero}")
    texto = valor.strip() if isinstance(valor, str) else ""
    try:
        if not _FORMATO_FECHA.match(texto):
            raise ValueError(texto)
        nacimiento = date.fromisoformat(texto)
    except ValueError as error:
        raise DatosReservaInvalidosError(
            f"La fecha_nacimiento del pasajero {numero} debe tener el formato YYYY-MM-DD"
        ) from error
    if nacimiento > hoy:
        raise DatosReservaInvalidosError(
            f"La fecha de nacimiento del pasajero {numero} no puede ser posterior a la fecha actual"
        )
    return nacimiento
