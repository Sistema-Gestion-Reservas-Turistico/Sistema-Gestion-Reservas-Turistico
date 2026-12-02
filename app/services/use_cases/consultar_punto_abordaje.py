"""HU-28: dónde y a qué hora debe presentarse el cliente para abordar.

Reserva (HU-57/NEW-05) → paquete → vínculo de transporte (HU-25/HU-47) →
ruta (NEW-03) → parada marcada como punto de abordaje → mapa (TEC-05).
"""

from app.domain.entities.reserva import ESTADO_CANCELADA
from app.domain.entities.ruta_transporte import ParadaRuta
from app.domain.exceptions.mapa_destino import ProveedorMapaDestinoNoDisponibleError
from app.domain.exceptions.punto_abordaje import (
    IdentificadorReservaInvalidoError,
    PersistenciaAbordajeError,
    ProveedorMapaAbordajeError,
    PuntoAbordajeNoDefinidoError,
    ReservaCanceladaAbordajeError,
    ReservaClienteNoEncontradaError,
)
from app.domain.interfaces.mapa_destino import ProveedorMapaDestino
from app.domain.interfaces.reserva import ReservaRepository
from app.domain.interfaces.ruta_transporte import RutaTransporteRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.domain.models.punto_abordaje import (
    MENSAJE_PUNTO_ABORDAJE,
    PuntoAbordajeData,
    PuntoAbordajeResponse,
)


class ConsultarPuntoAbordajeUseCase:
    def __init__(
        self,
        reservas: ReservaRepository,
        vinculos: VinculoTransporteRepository,
        rutas: RutaTransporteRepository,
        mapas: ProveedorMapaDestino,
    ) -> None:
        self._reservas = reservas
        self._vinculos = vinculos
        self._rutas = rutas
        self._mapas = mapas

    def ejecutar(self, id_reserva: int | str, id_cliente: int) -> PuntoAbordajeResponse:
        # 1. Identificador (400).
        id_validado = _validar_id_reserva(id_reserva)

        try:
            # 2. Reserva del cliente (404; una ajena responde igual que una inexistente).
            reserva = self._reservas.obtener_por_id(id_validado)
            if reserva is None or not reserva.pertenece_a(id_cliente):
                raise ReservaClienteNoEncontradaError()
            if reserva.estado_reserva == ESTADO_CANCELADA:
                raise ReservaCanceladaAbordajeError()

            # 3. Ruta del paquete: la del vínculo de transporte vigente.
            vinculos = sorted(
                (v for v in self._vinculos.listar_por_paquete(reserva.id_paquete) if v.vigente),
                key=lambda v: v.id_vinculo,
            )
            vinculo = vinculos[0] if vinculos else None
            ruta = self._rutas.obtener_por_id(vinculo.id_ruta) if vinculo else None
        except (ReservaClienteNoEncontradaError, ReservaCanceladaAbordajeError):
            raise
        except Exception as error:
            raise PersistenciaAbordajeError() from error

        # 4. Parada marcada como punto de abordaje, con coordenadas.
        punto = _punto_de_abordaje(ruta.paradas) if ruta else None
        if vinculo is None or punto is None:
            raise PuntoAbordajeNoDefinidoError()

        # 5. API_GoogleMaps (503 si no responde).
        try:
            url_mapa = self._mapas.generar_url_mapa(punto.latitud, punto.longitud)
        except (ProveedorMapaDestinoNoDisponibleError, Exception) as error:
            raise ProveedorMapaAbordajeError() from error

        return PuntoAbordajeResponse(
            mensaje=MENSAJE_PUNTO_ABORDAJE,
            data=PuntoAbordajeData(
                id_reserva=reserva.id_reserva,
                nombre_punto=punto.nombre,
                latitud=punto.latitud,
                longitud=punto.longitud,
                fecha_abordaje=vinculo.fecha_inicio.isoformat(),
                hora_abordaje=punto.hora_programada,
                url_mapa=url_mapa,
            ),
        )


def _punto_de_abordaje(paradas: tuple[ParadaRuta, ...]) -> ParadaRuta | None:
    """El primero en el tiempo si la ruta tiene varios puntos de abordaje."""
    candidatos = [p for p in paradas if p.es_punto_abordaje and p.tiene_coordenadas]
    return min(
        candidatos,
        key=lambda p: (p.hora_programada is None, p.hora_programada or "", p.orden),
        default=None,
    )


def _validar_id_reserva(id_reserva: int | str) -> int:
    if isinstance(id_reserva, str):
        texto = id_reserva.strip()
        id_reserva = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_reserva, bool) or not isinstance(id_reserva, int) or id_reserva <= 0:
        raise IdentificadorReservaInvalidoError()
    return id_reserva
