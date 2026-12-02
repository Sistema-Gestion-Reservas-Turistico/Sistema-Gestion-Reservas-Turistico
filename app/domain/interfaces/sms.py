from abc import ABC, abstractmethod


class ProveedorSms(ABC):
    """Puerto hacia API_Twilio_SMS (TEC-07).

    Las credenciales viven solo en el adaptador. Lanza cualquier excepción si
    el proveedor no responde; quien lo usa decide si eso detiene el flujo.
    """

    @abstractmethod
    def enviar(self, telefono: str, mensaje: str) -> None:
        raise NotImplementedError
