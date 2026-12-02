"""HU-24 (b): tarea programada (TEC-08) que avisa por correo (TEC-07) antes de
que venza un documento del vehículo.

Avisa una sola vez por documento, cuando le quedan ``dias_alerta`` días o
menos (y aún no ha vencido). Si el correo falla, el documento queda
pendiente y se reintenta en la siguiente ejecución.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from app.domain.interfaces.documento_vehiculo import DocumentoVehiculoRepository
from app.domain.interfaces.notificacion_correo import NotificacionCorreoService
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia


_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ResultadoAlertas:
    enviadas: int
    fallidas: int


class EnviarAlertasVencimientoUseCase:
    def __init__(
        self,
        documentos: DocumentoVehiculoRepository,
        vehiculos: VehiculoRepository,
        usuarios: UsuarioRepository,
        correo: NotificacionCorreoService,
        dias_alerta: int,
        hoy: Callable[[], date] = hoy_en_colombia,
    ) -> None:
        self._documentos = documentos
        self._vehiculos = vehiculos
        self._usuarios = usuarios
        self._correo = correo
        self._dias_alerta = dias_alerta
        self._hoy = hoy

    def ejecutar(self) -> ResultadoAlertas:
        hoy = self._hoy()
        enviadas = fallidas = 0
        for documento in self._documentos.listar():
            dias = documento.dias_para_vencer(hoy)
            if documento.alerta_enviada or not 0 <= dias <= self._dias_alerta:
                continue
            vehiculo = self._vehiculos.obtener_por_id(documento.id_vehiculo)
            conductor = (
                self._usuarios.buscar_por_id(vehiculo.id_conductor)
                if vehiculo is not None and vehiculo.id_conductor is not None
                else None
            )
            if conductor is None:
                continue  # sin conductor a quién avisar
            try:
                self._correo.enviar_alerta_vencimiento_documento(
                    conductor, vehiculo.placa, documento.tipo_documento,
                    documento.fecha_vencimiento, dias,
                )
            except Exception:  # se reintenta en la próxima ejecución
                _logger.exception("No fue posible enviar la alerta del documento %s", documento.id_documento)
                fallidas += 1
                continue
            self._documentos.marcar_alerta_enviada(documento.id_documento)
            enviadas += 1
        return ResultadoAlertas(enviadas=enviadas, fallidas=fallidas)
