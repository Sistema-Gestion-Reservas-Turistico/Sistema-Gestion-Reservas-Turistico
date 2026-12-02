from abc import ABC, abstractmethod
from datetime import date, datetime

from app.domain.entities.usuario import Usuario


class NotificacionCorreoService(ABC):
    @abstractmethod
    def enviar_enlace_activacion(
        self,
        correo: str,
        nombres: str,
        enlace_activacion: str,
        horas_vigencia: int,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def enviar_aviso_bloqueo_cuenta(
        self,
        usuario: Usuario,
        fecha_hora_bloqueo: datetime,
        bloqueada_hasta: datetime,
    ) -> None:
        raise NotImplementedError

    @abstractmethod
    def enviar_alerta_vencimiento_documento(
        self,
        conductor: Usuario,
        placa: str,
        tipo_documento: str,
        fecha_vencimiento: date,
        dias_para_vencer: int,
    ) -> None:
        """HU-24: aviso al conductor de que un documento del vehículo vence pronto."""
        raise NotImplementedError
