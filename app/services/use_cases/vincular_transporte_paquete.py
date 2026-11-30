"""HU-47: vincula una ruta y un vehículo a un paquete en BORRADOR.

La regla vive en ``AsignadorTransporte`` (compartida con HU-25); aquí solo
se valida la entrada y se arma la respuesta de este endpoint.
"""

from app.domain.exceptions.vinculo_transporte import DatosVinculoInvalidosError
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.ruta_transporte import (
    RutaTransporteRepository,
    VehiculoRepository,
)
from app.domain.interfaces.vinculo_transporte import (
    DisponibilidadVehiculoService,
    VinculoTransporteRepository,
)
from app.domain.models.vinculo_transporte import (
    MENSAJE_TRANSPORTE_VINCULADO,
    VincularTransporteCreate,
    VinculoTransporteData,
    VinculoTransporteResponse,
)
from app.services.use_cases.asignar_transporte import AsignadorTransporte
from app.services.validators.paquete import validar_id_paquete


class VincularTransportePaqueteUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        rutas: RutaTransporteRepository,
        vehiculos: VehiculoRepository,
        vinculos: VinculoTransporteRepository,
        disponibilidad: DisponibilidadVehiculoService,
    ) -> None:
        self._asignador = AsignadorTransporte(
            paquetes, rutas, vehiculos, vinculos, disponibilidad
        )

    def ejecutar(
        self, id_paquete: int | str, datos: VincularTransporteCreate
    ) -> VinculoTransporteResponse:
        id_paquete = validar_id_paquete(id_paquete)
        id_ruta, id_vehiculo = _validar_cuerpo(datos)

        asignacion = self._asignador.asignar(id_paquete, id_ruta, id_vehiculo)
        vinculo, vehiculo = asignacion.vinculo, asignacion.vehiculo

        return VinculoTransporteResponse(
            mensaje=MENSAJE_TRANSPORTE_VINCULADO,
            data=VinculoTransporteData(
                id_paquete=vinculo.id_paquete,
                id_ruta=vinculo.id_ruta,
                id_vehiculo=vinculo.id_vehiculo,
                placa=vehiculo.placa,
                capacidad=vehiculo.capacidad,
                fecha_inicio=vinculo.fecha_inicio.isoformat(),
                fecha_fin=vinculo.fecha_fin.isoformat(),
                estado_vinculo=vinculo.estado_vinculo,
            ),
        )


def _validar_cuerpo(datos: VincularTransporteCreate) -> tuple[int, int]:
    if datos.id_ruta is None or datos.id_vehiculo is None:
        raise DatosVinculoInvalidosError("Debe indicar la ruta y el vehículo a vincular")
    for valor in (datos.id_ruta, datos.id_vehiculo):
        if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
            raise DatosVinculoInvalidosError(
                "Los identificadores de la ruta y del vehículo deben ser enteros positivos"
            )
    return datos.id_ruta, datos.id_vehiculo
