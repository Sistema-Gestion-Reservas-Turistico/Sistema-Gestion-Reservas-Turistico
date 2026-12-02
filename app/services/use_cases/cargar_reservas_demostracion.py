"""Reservas de demostración para HU-57 mientras no exista la que crea reservas.

Todas son del cliente de prueba (cliente.activo@correo.com):
- 9001 PENDIENTE_PAGO con método PSE: admite cambiar el método (HU-57) y
  pagar (Caso 1 de HU-58).
- 9002 PAGADA y 9003 CANCELADA: ya no admiten cambios (409).

Es idempotente. Si el cliente de prueba no existe, no crea nada.
"""

from app.domain.entities.reserva import ESTADO_CANCELADA, ESTADO_PAGADA, Reserva
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.services.use_cases.cargar_parametros_usuarios import CORREO_CLIENTE_PRUEBA


class CargarReservasDemostracion:
    def __init__(self, reservas: ReservaRepository, usuarios: UsuarioRepository) -> None:
        self._reservas = reservas
        self._usuarios = usuarios

    def ejecutar(self) -> None:
        cliente = self._usuarios.buscar_por_correo(CORREO_CLIENTE_PRUEBA)
        if cliente is None:
            return
        for reserva in (
            Reserva(9001, cliente.id, id_paquete=301, cantidad_personas=2, metodo_pago="PSE"),
            Reserva(
                9002,
                cliente.id,
                id_paquete=302,
                cantidad_personas=1,
                estado_reserva=ESTADO_PAGADA,
                metodo_pago="TARJETA_CREDITO",
            ),
            Reserva(9003, cliente.id, id_paquete=301, estado_reserva=ESTADO_CANCELADA),
        ):
            self._reservas.crear_si_no_existe(reserva)
