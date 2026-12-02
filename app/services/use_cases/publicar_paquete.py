"""HU-50: consolida el costo de los componentes y publica el paquete."""

from decimal import Decimal

from app.domain.entities.costeo_paquete import CosteoPaquete
from app.domain.entities.paquete_turistico import ESTADO_BORRADOR, PaqueteTuristico
from app.domain.exceptions.paquete_turistico import PaqueteNoEncontradoError
from app.domain.exceptions.publicacion_paquete import (
    ComponentesFaltantesError,
    PaqueteYaPublicadoError,
    PersistenciaPublicacionError,
    TarifasFaltantesError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import AsignacionAlojamientoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas import TarifaTransporteRepository
from app.domain.interfaces.tarifas_paquete import TarifasPaqueteRepository
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.domain.models.publicacion_paquete import (
    MENSAJE_PAQUETE_PUBLICADO,
    PublicacionPaqueteResponse,
)
from app.services.use_cases.calcular_costeo_paquete import CalculadoraCosteoPaquete
from app.services.validators.paquete import validar_id_paquete


class PublicarPaqueteUseCase:
    """Los costos se calculan en el momento de publicar con las tarifas
    vigentes; así, cualquier cambio de tarifa mientras el paquete está en
    BORRADOR queda reflejado en el precio publicado. El cálculo está en
    ``CalculadoraCosteoPaquete`` (tarifas NEW-07 o de referencia).
    """

    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        vinculos: VinculoTransporteRepository,
        asignaciones: AsignacionAlojamientoRepository,
        alojamientos: AlojamientoRepository,
        tarifas_transporte: TarifaTransporteRepository,
        tasa_impuestos: Decimal,
        tarifas_paquete: TarifasPaqueteRepository | None = None,
    ) -> None:
        self._paquetes = paquetes
        # El mismo cálculo que expone API_INT_CosteoTotal (HU-58 y HU-59).
        self._calculadora = CalculadoraCosteoPaquete(
            vinculos, asignaciones, alojamientos, tarifas_transporte, tasa_impuestos, tarifas_paquete
        )

    def ejecutar(self, id_paquete: int | str) -> PublicacionPaqueteResponse:
        id_paquete = validar_id_paquete(id_paquete)
        try:
            paquete = self._paquetes.obtener_por_id(id_paquete)
            if paquete is None:
                raise PaqueteNoEncontradoError()
            if paquete.estado != ESTADO_BORRADOR:
                raise PaqueteYaPublicadoError()
            costeo = self._costear(paquete)
            publicado = self._paquetes.publicar(id_paquete, costeo.total)
        except (
            PaqueteNoEncontradoError,
            PaqueteYaPublicadoError,
            ComponentesFaltantesError,
            TarifasFaltantesError,
        ):
            raise
        except Exception as error:
            raise PersistenciaPublicacionError() from error

        return PublicacionPaqueteResponse(
            mensaje=MENSAJE_PAQUETE_PUBLICADO,
            id_paquete=publicado.id_paquete,
            estado=publicado.estado,
            costeo=costeo,
        )

    def _costear(self, paquete: PaqueteTuristico) -> CosteoPaquete:
        return self._calculadora.costear(paquete)
