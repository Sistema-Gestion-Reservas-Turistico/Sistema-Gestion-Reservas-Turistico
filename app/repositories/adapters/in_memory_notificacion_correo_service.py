import logging
from dataclasses import dataclass
from datetime import date, datetime
from threading import Lock
from urllib.parse import parse_qs, urlparse

from app.domain.entities.usuario import Usuario
from app.domain.interfaces.notificacion_correo import NotificacionCorreoService


_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CorreoSeguridadEnviado:
    destinatario: str
    asunto: str
    cuerpo: str


class InMemoryNotificacionCorreoService(NotificacionCorreoService):
    def __init__(self) -> None:
        self.correos_enviados: list[CorreoSeguridadEnviado] = []
        self.fallar_envio = False
        self._lock = Lock()

    def enviar_enlace_activacion(
        self,
        correo: str,
        nombres: str,
        enlace_activacion: str,
        horas_vigencia: int,
    ) -> None:
        if self.fallar_envio:
            raise RuntimeError("No fue posible enviar el correo de activación")
        cuerpo = "\n".join(
            (
                f"Hola {nombres},",
                "Activa tu cuenta usando el siguiente enlace:",
                enlace_activacion,
                f"El enlace vence en {horas_vigencia} horas.",
            )
        )
        with self._lock:
            self.correos_enviados.append(
                CorreoSeguridadEnviado(
                    destinatario=correo,
                    asunto="Activa tu cuenta",
                    cuerpo=cuerpo,
                )
            )
        token_extraido = parse_qs(urlparse(enlace_activacion).query).get("token", [""])[0]
        detalle_token = f"\nToken: {token_extraido}" if token_extraido else ""
        print(
            f"\n[CORREO ACTIVACION] Para: {correo}\n"
            f"Enlace: {enlace_activacion}{detalle_token}\n",
            flush=True,
        )
        _logger.info(
            "Enlace de activación enviado a %s: %s", correo, enlace_activacion
        )

    def enviar_aviso_bloqueo_cuenta(
        self,
        usuario: Usuario,
        fecha_hora_bloqueo: datetime,
        bloqueada_hasta: datetime,
    ) -> None:
        if self.fallar_envio:
            raise RuntimeError("No fue posible enviar el correo de seguridad")

        ahora_texto = fecha_hora_bloqueo.strftime("%d/%m/%Y %H:%M")
        hora_fin = bloqueada_hasta.strftime("%H:%M")
        cuerpo = "\n".join(
            (
                f"Hola {usuario.nombres},",
                "Detectamos varios intentos fallidos de inicio de sesión en tu "
                "cuenta y la bloqueamos temporalmente por seguridad.",
                f"Bloqueo: {ahora_texto}",
                f"Podrás volver a intentarlo a las {hora_fin}.",
                "Si fuiste tú, espera a que termine el bloqueo e ingresa con tu "
                "contraseña. Si no reconoces esta actividad, comunícate con nosotros.",
            )
        )
        with self._lock:
            self.correos_enviados.append(
                CorreoSeguridadEnviado(
                    destinatario=usuario.correo,
                    asunto="Bloqueo temporal de tu cuenta",
                    cuerpo=cuerpo,
                )
            )
        print(
            f"\n[CORREO BLOQUEO] Para: {usuario.correo} | Hasta: {hora_fin}\n",
            flush=True,
        )

    def enviar_alerta_vencimiento_documento(
        self,
        conductor: Usuario,
        placa: str,
        tipo_documento: str,
        fecha_vencimiento: date,
        dias_para_vencer: int,
    ) -> None:
        if self.fallar_envio:
            raise RuntimeError("No fue posible enviar la alerta de vencimiento")
        cuerpo = "\n".join(
            (
                f"Hola {conductor.nombres},",
                f"El documento {tipo_documento} del vehículo {placa} vence el "
                f"{fecha_vencimiento.strftime('%d/%m/%Y')} (en {dias_para_vencer} días).",
                "Renuévalo a tiempo para seguir operando sin inconvenientes.",
            )
        )
        with self._lock:
            self.correos_enviados.append(
                CorreoSeguridadEnviado(
                    destinatario=conductor.correo,
                    asunto=f"Tu {tipo_documento} vence pronto",
                    cuerpo=cuerpo,
                )
            )
        print(
            f"\n[CORREO VENCIMIENTO] Para: {conductor.correo} | {placa} {tipo_documento} "
            f"vence en {dias_para_vencer} días\n",
            flush=True,
        )
