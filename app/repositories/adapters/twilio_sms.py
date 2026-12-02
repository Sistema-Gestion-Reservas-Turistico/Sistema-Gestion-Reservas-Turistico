"""Adaptadores de API_Twilio_SMS (TEC-07) para la alerta de pago rechazado
(HU-56).

- ``TwilioSms`` envía el mensaje con la API REST de Twilio (Messages) usando
  autenticación básica con el Account SID y el Auth Token.
- ``SmsSimulado`` se usa cuando no hay credenciales configuradas (desarrollo
  y pruebas): guarda los mensajes y los deja en el log.
"""

import base64
import logging
from collections.abc import Callable
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.domain.interfaces.sms import ProveedorSms


URL_MENSAJES_TWILIO = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
INDICATIVO_COLOMBIA = "+57"


def telefono_e164(telefono: str) -> str:
    """'300 123 4567' -> '+573001234567'; un número que ya trae '+' se respeta."""
    digitos = "".join(c for c in telefono if c.isdigit())
    if telefono.strip().startswith("+"):
        return f"+{digitos}"
    return f"{INDICATIVO_COLOMBIA}{digitos}"


class TwilioSms(ProveedorSms):
    def __init__(
        self,
        account_sid: str,
        auth_token: str,
        numero_origen: str,
        timeout_segundos: float = 5.0,
        abrir_url: Callable = urlopen,
    ) -> None:
        self._sid = account_sid
        self._token = auth_token
        self._origen = numero_origen
        self._timeout = timeout_segundos
        self._abrir_url = abrir_url  # se reemplaza en las pruebas

    def enviar(self, telefono: str, mensaje: str) -> None:
        cuerpo = urlencode({"To": telefono_e164(telefono), "From": self._origen, "Body": mensaje}).encode()
        credenciales = base64.b64encode(f"{self._sid}:{self._token}".encode()).decode()
        solicitud = Request(
            URL_MENSAJES_TWILIO.format(sid=self._sid),
            data=cuerpo,
            method="POST",
            headers={
                "Authorization": f"Basic {credenciales}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        # Un error HTTP (4xx/5xx) o un timeout se propagan: el aviso no se envió.
        with self._abrir_url(solicitud, timeout=self._timeout) as respuesta:
            respuesta.read()


class SmsSimulado(ProveedorSms):
    def __init__(self) -> None:
        self.enviados: list[tuple[str, str]] = []

    def enviar(self, telefono: str, mensaje: str) -> None:
        destino = telefono_e164(telefono)
        self.enviados.append((destino, mensaje))
        logging.getLogger(__name__).info("[SMS SIMULADO] %s: %s", destino, mensaje)
