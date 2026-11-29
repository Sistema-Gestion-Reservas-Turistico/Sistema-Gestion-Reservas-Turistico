"""HU-19: estado del destino y avisos vigentes a la fecha actual."""

from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone

from app.domain.exceptions.avisos_destino import PersistenciaAvisosDestinoError
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.interfaces.destino import DestinoRepository
from app.domain.models.avisos_destino import (
    MENSAJE_AVISOS_EXITOSO,
    MENSAJE_SIN_AVISOS,
    AvisoDestinoItem,
    AvisosDestinoData,
    AvisosDestinoResponse,
)
from app.services.validators.destino import validar_id_destino


_ZONA_HORARIA_COLOMBIA = timezone(timedelta(hours=-5))


def hoy_en_colombia() -> date:
    """Fecha actual en Colombia: a las 8 p. m. del 31 (UTC-5) aún es el 31."""
    return datetime.now(_ZONA_HORARIA_COLOMBIA).date()


class ConsultarAvisosDestinoUseCase:
    def __init__(
        self,
        destinos: DestinoRepository,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._destinos = destinos
        self._hoy = hoy  # se reemplaza en las pruebas para fijar la fecha

    def ejecutar(self, id_destino: int | str) -> AvisosDestinoResponse:
        id_validado = validar_id_destino(id_destino)
        try:
            destino = self._destinos.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaAvisosDestinoError() from error
        if destino is None or not destino.activo:
            raise DestinoActivoNoEncontradoError()

        avisos = [
            AvisoDestinoItem(
                id_aviso=aviso.id_aviso,
                tipo=aviso.tipo,
                mensaje=aviso.mensaje,
                vigente_desde=_iso(aviso.vigente_desde),
                vigente_hasta=_iso(aviso.vigente_hasta),
            )
            for aviso in destino.avisos_vigentes(self._hoy())
        ]
        data = AvisosDestinoData(
            id_destino=destino.id_destino,
            estado_destino=destino.estado_destino,  # siempre, haya o no avisos
            total_avisos=len(avisos),
            avisos=avisos,
        )
        if not avisos:
            return AvisosDestinoResponse(mensaje=MENSAJE_SIN_AVISOS, data=data, success=False)
        return AvisosDestinoResponse(mensaje=MENSAJE_AVISOS_EXITOSO, data=data, success=True)


def _iso(dia: date | None) -> str | None:
    return dia.isoformat() if dia is not None else None
