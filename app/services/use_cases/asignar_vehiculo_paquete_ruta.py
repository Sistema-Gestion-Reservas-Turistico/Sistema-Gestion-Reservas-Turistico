"""HU-25: asigna un vehículo a un paquete y a su ruta desde Transporte.

Usa la misma regla y el mismo repositorio que HU-47 (``AsignadorTransporte``);
cambian la entrada (todo en el cuerpo), la respuesta y los mensajes 400/503.
"""

from app.domain.exceptions.vinculo_transporte import (
    DatosAsignacionInvalidosError,
    PersistenciaVinculoError,
)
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
    MENSAJE_VEHICULO_ASIGNADO,
    AsignacionVehiculoData,
    AsignacionVehiculoResponse,
    AsignarVehiculoCreate,
)
from app.services.use_cases.asignar_transporte import AsignadorTransporte


DATOS_INCOMPLETOS = "Debe indicar el vehículo, el paquete y la ruta"
IDS_INVALIDOS = (
    "Los identificadores del vehículo, el paquete y la ruta deben ser enteros positivos"
)


class AsignarVehiculoPaqueteRutaUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        rutas: RutaTransporteRepository,
        vehiculos: VehiculoRepository,
        vinculos: VinculoTransporteRepository,
        disponibilidad: DisponibilidadVehiculoService,
    ) -> None:
        self._asignador = AsignadorTransporte(
            paquetes,
            rutas,
            vehiculos,
            vinculos,
            disponibilidad,
            mensaje_persistencia=PersistenciaVinculoError.ASIGNAR,
        )

    def ejecutar(self, datos: AsignarVehiculoCreate) -> AsignacionVehiculoResponse:
        id_vehiculo, id_paquete, id_ruta = _validar_cuerpo(datos)

        asignacion = self._asignador.asignar(id_paquete, id_ruta, id_vehiculo)
        vinculo, vehiculo = asignacion.vinculo, asignacion.vehiculo

        return AsignacionVehiculoResponse(
            mensaje=MENSAJE_VEHICULO_ASIGNADO,
            data=AsignacionVehiculoData(
                id_asignacion=vinculo.id_vinculo,
                id_vehiculo=vinculo.id_vehiculo,
                placa=vehiculo.placa,
                id_paquete=vinculo.id_paquete,
                id_ruta=vinculo.id_ruta,
                fecha_inicio=vinculo.fecha_inicio.isoformat(),
                fecha_fin=vinculo.fecha_fin.isoformat(),
                estado=vinculo.estado_vinculo,
            ),
        )


def _validar_cuerpo(datos: AsignarVehiculoCreate) -> tuple[int, int, int]:
    ids = (datos.id_vehiculo, datos.id_paquete, datos.id_ruta)
    if any(valor is None for valor in ids):
        raise DatosAsignacionInvalidosError(DATOS_INCOMPLETOS)
    for valor in ids:
        if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
            raise DatosAsignacionInvalidosError(IDS_INVALIDOS)
    return ids
