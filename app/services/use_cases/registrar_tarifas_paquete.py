"""NEW-07: registra el costo de cada componente vinculado al paquete.

HU-50 consolida el precio con estas tarifas al publicar.
"""

import math
from decimal import Decimal

from app.domain.entities.paquete_turistico import ESTADO_BORRADOR
from app.domain.entities.tarifas_paquete import (
    ESTADO_TARIFAS_COMPLETAS,
    MONEDA_COP,
    TarifasPaquete,
)
from app.domain.exceptions.paquete_turistico import PaqueteNoEncontradoError
from app.domain.exceptions.tarifas_paquete import (
    COSTO_INVALIDO,
    DatosTarifasInvalidosError,
    PaquetePublicadoTarifasError,
    PersistenciaTarifasError,
)
from app.domain.interfaces.asignacion_alojamiento import AsignacionAlojamientoRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.tarifas_paquete import (
    PlanAlimentacionRepository,
    TarifasPaqueteRepository,
)
from app.domain.interfaces.vinculo_transporte import VinculoTransporteRepository
from app.domain.models.tarifas_paquete import (
    MENSAJE_TARIFAS_REGISTRADAS,
    RegistrarTarifasCreate,
    TarifasPaqueteData,
    TarifasPaqueteResponse,
)
from app.services.validators.paquete import validar_id_paquete


class RegistrarTarifasPaqueteUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        vinculos: VinculoTransporteRepository,
        asignaciones: AsignacionAlojamientoRepository,
        planes: PlanAlimentacionRepository,
        tarifas: TarifasPaqueteRepository,
    ) -> None:
        self._paquetes = paquetes
        self._vinculos = vinculos
        self._asignaciones = asignaciones
        self._planes = planes
        self._tarifas = tarifas

    def ejecutar(
        self, id_paquete: int | str, datos: RegistrarTarifasCreate
    ) -> TarifasPaqueteResponse:
        # 1. Formato de la solicitud (400), antes de consultar el paquete.
        id_paquete = validar_id_paquete(id_paquete)
        if datos.costo_transporte is None or datos.costo_alojamiento is None:
            raise DatosTarifasInvalidosError(
                "Los costos de transporte y alojamiento son obligatorios"
            )
        transporte = _costo(datos.costo_transporte)
        alojamiento = _costo(datos.costo_alojamiento)
        alimentacion = None if datos.costo_alimentacion is None else _costo(datos.costo_alimentacion)
        _validar_moneda(datos.moneda)

        try:
            # 2. Paquete existente (404) y en BORRADOR (409).
            paquete = self._paquetes.obtener_por_id(id_paquete)
            if paquete is None:
                raise PaqueteNoEncontradoError()
            if paquete.estado != ESTADO_BORRADOR:
                raise PaquetePublicadoTarifasError()

            # 3. Cada costo debe corresponder a un componente vinculado (400).
            tiene_transporte = any(v.vigente for v in self._vinculos.listar_por_paquete(id_paquete))
            tiene_alojamiento = any(
                a.vigente for a in self._asignaciones.listar_por_paquete(id_paquete)
            )
            tiene_plan = self._planes.tiene_plan(id_paquete)
        except (PaqueteNoEncontradoError, PaquetePublicadoTarifasError):
            raise
        except Exception as error:
            raise PersistenciaTarifasError() from error

        if not tiene_transporte:
            raise DatosTarifasInvalidosError(
                "El paquete no tiene transporte vinculado; no se puede registrar costo_transporte"
            )
        if not tiene_alojamiento:
            raise DatosTarifasInvalidosError(
                "El paquete no tiene alojamiento asignado; no se puede registrar costo_alojamiento"
            )
        if tiene_plan and alimentacion is None:
            raise DatosTarifasInvalidosError(
                "El paquete tiene plan de alimentación; costo_alimentacion es obligatorio"
            )
        if not tiene_plan and alimentacion:  # None o 0 se aceptan sin plan
            raise DatosTarifasInvalidosError(
                "El paquete no tiene plan de alimentación; no se puede registrar costo_alimentacion"
            )

        # 4. Registro: reemplaza las tarifas anteriores.
        try:
            guardadas = self._tarifas.guardar(
                TarifasPaquete(
                    id_paquete=id_paquete,
                    costo_transporte=transporte,
                    costo_alojamiento=alojamiento,
                    costo_alimentacion=alimentacion or Decimal("0"),
                    moneda=MONEDA_COP,
                )
            )
        except Exception as error:
            raise PersistenciaTarifasError() from error

        return TarifasPaqueteResponse(
            mensaje=MENSAJE_TARIFAS_REGISTRADAS,
            data=TarifasPaqueteData(
                id_paquete=guardadas.id_paquete,
                costo_transporte=_json(guardadas.costo_transporte),
                costo_alojamiento=_json(guardadas.costo_alojamiento),
                costo_alimentacion=_json(guardadas.costo_alimentacion),
                moneda=guardadas.moneda,
                subtotal_parcial=_json(guardadas.subtotal_parcial),
                # Los costos obligatorios se validan arriba: si se guardaron, están completas.
                estado_tarifas=ESTADO_TARIFAS_COMPLETAS,
            ),
        )


def _costo(valor: object) -> Decimal:
    if (
        isinstance(valor, bool)
        or not isinstance(valor, (int, float))
        or (isinstance(valor, float) and not math.isfinite(valor))
        or valor < 0
    ):
        raise DatosTarifasInvalidosError(COSTO_INVALIDO)
    return Decimal(str(valor))


def _validar_moneda(moneda: str | None) -> None:
    if not isinstance(moneda, str) or moneda.strip().upper() != MONEDA_COP:
        raise DatosTarifasInvalidosError("La moneda debe ser COP")


def _json(monto: Decimal) -> int | float:
    """4500000 se muestra como entero; 4500000.50 conserva los centavos."""
    return int(monto) if monto == monto.to_integral_value() else float(monto)
