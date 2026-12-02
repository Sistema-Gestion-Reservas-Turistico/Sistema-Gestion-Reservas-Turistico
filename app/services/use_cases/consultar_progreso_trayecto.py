"""HU-30: avance del viaje de una ruta en una fecha, por hora programada,
para la barra de progreso del cliente."""

import re
from collections.abc import Callable
from datetime import date, datetime, time

from app.domain.entities.ruta_transporte import ParadaRuta
from app.domain.entities.viaje_programado import ESTADO_VIAJE_FINALIZADO, ViajeProgramado
from app.domain.exceptions.mapa_ruta import IdentificadorRutaInvalidoError
from app.domain.exceptions.progreso_trayecto import (
    FechaProgresoInvalidaError,
    PersistenciaProgresoError,
    ViajeNoProgramadoError,
)
from app.domain.interfaces.ruta_transporte import RutaTransporteRepository
from app.domain.interfaces.viaje_programado import ViajeProgramadoRepository
from app.domain.models.progreso_trayecto import (
    MENSAJE_PROGRESO,
    ProgresoTrayectoData,
    ProgresoTrayectoResponse,
)
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ConsultarProgresoTrayectoUseCase:
    def __init__(
        self,
        rutas: RutaTransporteRepository,
        viajes: ViajeProgramadoRepository,
        ahora: Callable[[], datetime] = ahora_en_colombia,
    ) -> None:
        self._rutas = rutas
        self._viajes = viajes
        self._ahora = ahora

    def ejecutar(self, id_ruta: int | str, fecha: str | None) -> ProgresoTrayectoResponse:
        # 1. Formato (400).
        id_validado = _validar_id_ruta(id_ruta)
        dia = _validar_fecha(fecha)

        try:
            # 2. Ruta con viaje programado en la fecha (404).
            ruta = self._rutas.obtener_por_id(id_validado)
            viaje = self._viajes.obtener(id_validado, dia) if ruta is not None else None
        except Exception as error:
            raise PersistenciaProgresoError() from error
        if ruta is None or viaje is None:
            raise ViajeNoProgramadoError()

        # 3. Avance por hora programada, con la hora actual de Colombia.
        ahora = self._ahora()
        estado = viaje.estado_en(ahora)
        return ProgresoTrayectoResponse(
            mensaje=MENSAJE_PROGRESO,
            data=ProgresoTrayectoData(
                id_ruta=id_validado,
                fecha=dia.isoformat(),
                hora_inicio=viaje.hora_inicio.strftime("%H:%M"),
                hora_fin=viaje.hora_fin.strftime("%H:%M"),
                hora_consulta=ahora.strftime("%H:%M"),
                porcentaje_avance=viaje.porcentaje_en(ahora),
                paradas_completadas=_paradas_completadas(ruta.paradas, viaje, ahora, estado),
                total_paradas=len(ruta.paradas),
                estado_viaje=estado,
            ),
        )


def _paradas_completadas(
    paradas: tuple[ParadaRuta, ...], viaje: ViajeProgramado, ahora: datetime, estado: str
) -> int:
    """Una parada está completada cuando su hora programada ya llegó.

    Al finalizar el viaje cuentan todas, también las que no tienen hora.
    """
    if estado == ESTADO_VIAJE_FINALIZADO:
        return len(paradas)
    completadas = 0
    for parada in paradas:
        hora = _hora(parada.hora_programada)
        if hora is not None and datetime.combine(viaje.fecha, hora, tzinfo=ahora.tzinfo) <= ahora:
            completadas += 1
    return completadas


def _hora(texto: str | None) -> time | None:
    try:
        return time.fromisoformat(texto) if texto else None
    except ValueError:
        return None


def _validar_id_ruta(id_ruta: int | str) -> int:
    if isinstance(id_ruta, str):
        texto = id_ruta.strip()
        id_ruta = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_ruta, bool) or not isinstance(id_ruta, int) or id_ruta <= 0:
        raise IdentificadorRutaInvalidoError()
    return id_ruta


def _validar_fecha(fecha: str | None) -> date:
    if fecha is None or not fecha.strip():
        raise FechaProgresoInvalidaError("Debe indicar la fecha del viaje en formato YYYY-MM-DD")
    texto = fecha.strip()
    try:
        if not _FORMATO_FECHA.match(texto):
            raise ValueError(texto)
        return date.fromisoformat(texto)
    except ValueError as error:
        raise FechaProgresoInvalidaError() from error
