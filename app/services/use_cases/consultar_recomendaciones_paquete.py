"""HU-53: ropa, calzado y equipo sugerido para el viaje."""

from app.domain.exceptions.recomendaciones_paquete import (
    PaquetePublicadoNoEncontradoError,
    PersistenciaRecomendacionesError,
)
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.models.recomendaciones_paquete import (
    MENSAJE_RECOMENDACIONES,
    MENSAJE_SIN_RECOMENDACIONES,
    RecomendacionesPaqueteData,
    RecomendacionesPaqueteResponse,
    RecomendacionItem,
)
from app.services.validators.paquete import validar_id_paquete


class ConsultarRecomendacionesPaqueteUseCase:
    def __init__(self, paquetes: PaqueteTuristicoRepository) -> None:
        self._paquetes = paquetes

    def ejecutar(self, id_paquete: int | str) -> RecomendacionesPaqueteResponse:
        # 1. Identificador numérico (400).
        id_validado = validar_id_paquete(id_paquete)

        # 2. Paquete PUBLICADO (404): un borrador no se muestra al cliente.
        try:
            paquete = self._paquetes.obtener_por_id(id_validado)
        except Exception as error:
            raise PersistenciaRecomendacionesError() from error
        if paquete is None or not paquete.visible_para_clientes:
            raise PaquetePublicadoNoEncontradoError()

        # 3. Agrupadas por tipo: ROPA, CALZADO y EQUIPO.
        recomendaciones = [
            RecomendacionItem(tipo=r.tipo, descripcion=r.descripcion)
            for r in paquete.recomendaciones_agrupadas()
        ]
        data = RecomendacionesPaqueteData(
            id_paquete=paquete.id_paquete,
            total=len(recomendaciones),
            recomendaciones=recomendaciones,
        )
        if not recomendaciones:
            return RecomendacionesPaqueteResponse(MENSAJE_SIN_RECOMENDACIONES, data, False)
        return RecomendacionesPaqueteResponse(MENSAJE_RECOMENDACIONES, data, True)
