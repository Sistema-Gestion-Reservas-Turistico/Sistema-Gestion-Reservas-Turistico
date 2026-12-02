"""HU-50: consolida el costo de los componentes y publica el paquete."""

from decimal import Decimal

from app.domain.entities.costeo_paquete import (
    COMPONENTE_ALOJAMIENTO,
    COMPONENTE_TRANSPORTE,
    CosteoPaquete,
    redondear_monto,
)
from app.domain.entities.paquete_turistico import (
    ESTADO_BORRADOR,
    PaqueteTuristico,
    calcular_duracion_dias,
)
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
from app.services.validators.paquete import validar_id_paquete


class PublicarPaqueteUseCase:
    """Los costos se calculan en el momento de publicar con las tarifas
    vigentes; así, cualquier cambio de tarifa mientras el paquete está en
    BORRADOR queda reflejado en el precio publicado.

    Si el paquete tiene tarifas registradas en NEW-07, se usan esas. Si no,
    se calculan con las tarifas de referencia: valor por día del vehículo y
    precio por noche del alojamiento.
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
        self._vinculos = vinculos
        self._asignaciones = asignaciones
        self._alojamientos = alojamientos
        self._tarifas_transporte = tarifas_transporte
        self._tasa_impuestos = tasa_impuestos
        self._tarifas_paquete = tarifas_paquete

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
        vinculos = [v for v in self._vinculos.listar_por_paquete(paquete.id_paquete) if v.vigente]
        asignaciones = [
            a for a in self._asignaciones.listar_por_paquete(paquete.id_paquete) if a.vigente
        ]

        faltantes = []
        if not vinculos:
            faltantes.append(COMPONENTE_TRANSPORTE)
        if not asignaciones:
            faltantes.append(COMPONENTE_ALOJAMIENTO)
        if faltantes:
            raise ComponentesFaltantesError(faltantes)

        # NEW-07: tarifas registradas por el administrador para este paquete.
        registradas = (
            self._tarifas_paquete.obtener(paquete.id_paquete)
            if self._tarifas_paquete is not None
            else None
        )
        if registradas is not None:
            return CosteoPaquete(
                costo_transporte=redondear_monto(registradas.costo_transporte),
                costo_alojamiento=redondear_monto(registradas.costo_alojamiento),
                costo_alimentacion=redondear_monto(registradas.costo_alimentacion),
                tasa_impuestos=self._tasa_impuestos,
            )

        sin_tarifa = []
        costo_transporte = Decimal("0")
        for vinculo in vinculos:
            tarifa_dia = self._tarifas_transporte.obtener_tarifa_dia(vinculo.id_vehiculo)
            if tarifa_dia is None:
                sin_tarifa.append(COMPONENTE_TRANSPORTE)
                break
            dias = calcular_duracion_dias(vinculo.fecha_inicio, vinculo.fecha_fin)
            costo_transporte += tarifa_dia * dias

        costo_alojamiento = Decimal("0")
        for asignacion in asignaciones:
            precio_noche = self._precio_noche(asignacion.id_alojamiento, asignacion.tipo_habitacion)
            if precio_noche is None:
                sin_tarifa.append(COMPONENTE_ALOJAMIENTO)
                break
            costo_alojamiento += (
                precio_noche * asignacion.cantidad_habitaciones * asignacion.noches
            )
        if sin_tarifa:
            raise TarifasFaltantesError(sin_tarifa)

        return CosteoPaquete(
            costo_transporte=redondear_monto(costo_transporte),
            costo_alojamiento=redondear_monto(costo_alojamiento),
            # La alimentación (HU-49) es opcional; aún no existe, cuenta 0.
            costo_alimentacion=Decimal("0.00"),
            tasa_impuestos=self._tasa_impuestos,
        )

    def _precio_noche(self, id_alojamiento: int, tipo_habitacion: str) -> Decimal | None:
        """Tarifa del alojamiento: el precio_noche registrado en NEW-02."""
        alojamiento = self._alojamientos.obtener_por_id(id_alojamiento)
        if alojamiento is None:
            return None
        return next(
            (
                Decimal(str(h.precio_noche))
                for h in alojamiento.habitaciones
                if h.tipo_habitacion == tipo_habitacion
            ),
            None,
        )
