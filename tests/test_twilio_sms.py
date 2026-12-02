import base64
from urllib.parse import parse_qs

import pytest

from app.repositories.adapters.twilio_sms import SmsSimulado, TwilioSms, telefono_e164


class RespuestaFalsa:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return b'{"sid": "SM123", "status": "queued"}'


def test_envia_con_la_api_rest_de_twilio() -> None:
    capturadas = []

    def abrir(solicitud, timeout):
        capturadas.append((solicitud, timeout))
        return RespuestaFalsa()

    TwilioSms("AC123", "token", "+15005550006", 3.0, abrir).enviar("300 123 4567", "Pago rechazado")

    solicitud, timeout = capturadas[0]
    assert solicitud.full_url == "https://api.twilio.com/2010-04-01/Accounts/AC123/Messages.json"
    assert (solicitud.get_method(), timeout) == ("POST", 3.0)
    assert solicitud.get_header("Authorization") == "Basic " + base64.b64encode(b"AC123:token").decode()
    assert parse_qs(solicitud.data.decode()) == {
        "To": ["+573001234567"], "From": ["+15005550006"], "Body": ["Pago rechazado"],
    }


def test_twilio_caido_propaga_el_error() -> None:
    def abrir(solicitud, timeout):
        raise TimeoutError("sin respuesta")

    with pytest.raises(TimeoutError):
        TwilioSms("AC123", "token", "+15005550006", 3.0, abrir).enviar("3001234567", "x")


@pytest.mark.parametrize(
    ("telefono", "esperado"),
    [("3001234567", "+573001234567"), ("300-123-4567", "+573001234567"), ("+1 (415) 555-0100", "+14155550100")],
)
def test_telefono_e164(telefono, esperado) -> None:
    assert telefono_e164(telefono) == esperado


def test_sms_simulado_guarda_los_mensajes() -> None:
    sms = SmsSimulado()
    sms.enviar("3001234567", "Hola")
    assert sms.enviados == [("+573001234567", "Hola")]
