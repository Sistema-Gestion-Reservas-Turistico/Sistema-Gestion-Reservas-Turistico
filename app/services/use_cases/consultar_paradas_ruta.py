"""HU-27: cronograma de paradas de la ruta para el guía."""

from app.domain.entities.ruta_transporte import ParadaRuta
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.paradas_ruta import PersistenciaParadasError
from app.domain.interfaces.ruta_transporte import RutaTransporteRepository
from app.domain.models.paradas_ruta import (
    MENSAJE_PARADAS,
    MENSAJE_SIN_PARADAS,
    ParadaItem,
    ParadasRutaData,
    ParadasRutaResponse,
)
from app.services.validators.ruta_transporte import validar_id_ruta


class ConsultarParadasRutaUseCase:
    def __init__(self, rutas: RutaTransporteRepository) -> None:
        self._rutas = rutas

    def ejecutar(self, id_ruta: int | str) -> ParadasRutaResponse:
        # 1. Identificador (400).
        id_validado = validar_id_ruta(id_ruta)

        # 2. Ruta existente (404).
        try:
            ruta = self._rutas.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaParadasError() from error
        if ruta is None:
            raise RutaNoEncontradaError()

        # 3. Orden cronológico.
        paradas = [
            ParadaItem(
                orden=parada.orden,
                nombre=parada.nombre,
                tipo_parada=parada.tipo_parada,
                hora_programada=parada.hora_programada,
            )
            for parada in sorted(ruta.paradas, key=_clave_cronologica)
        ]
        data = ParadasRutaData(ruta.id_ruta, len(paradas), paradas)
        if not paradas:
            return ParadasRutaResponse(MENSAJE_SIN_PARADAS, data, False)
        return ParadasRutaResponse(MENSAJE_PARADAS, data, True)


def _clave_cronologica(parada: ParadaRuta) -> tuple:
    """Por hora programada ("07:00" < "08:30"); las que no tienen hora van al
    final, en el orden del recorrido."""
    return (parada.hora_programada is None, parada.hora_programada or "", parada.orden)
