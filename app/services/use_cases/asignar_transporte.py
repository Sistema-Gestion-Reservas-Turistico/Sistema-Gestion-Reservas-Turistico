"""Regla única para asignar un vehículo y una ruta a un paquete.

La usan HU-47 (POST /paquetes/admin/{id}/transporte, desde el paquete) y
HU-25 (POST /transporte/asignaciones, desde Transporte). Las dos guardan en
el mismo repositorio de vínculos, así que una asignación hecha por un
endpoint ocupa el vehículo para el otro y la ven HU-50 (costos) y el resto.
"""

from dataclasses import dataclass

from app.domain.entities.paquete_turistico import ESTADO_BORRADOR
from app.domain.entities.ruta_transporte import ESTADO_VEHICULO_ACTIVO, Vehiculo
from app.domain.entities.vinculo_transporte import (
    ESTADO_VINCULO_ASIGNADO,
    VinculoTransporte,
)
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.vinculo_transporte import (
    CapacidadInsuficienteError,
    PaqueteNoEditableError,
    PaqueteNoEncontradoError,
    PersistenciaVinculoError,
    VehiculoInactivoError,
    VehiculoNoDisponibleError,
    VehiculoNoEncontradoError,
    VinculoDuplicadoError,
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


@dataclass(frozen=True)
class AsignacionRealizada:
    vinculo: VinculoTransporte
    vehiculo: Vehiculo


class AsignadorTransporte:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        rutas: RutaTransporteRepository,
        vehiculos: VehiculoRepository,
        vinculos: VinculoTransporteRepository,
        disponibilidad: DisponibilidadVehiculoService,
        mensaje_persistencia: str = PersistenciaVinculoError.VINCULAR,
    ) -> None:
        self._paquetes = paquetes
        self._rutas = rutas
        self._vehiculos = vehiculos
        self._vinculos = vinculos
        self._disponibilidad = disponibilidad
        self._mensaje_persistencia = mensaje_persistencia

    def asignar(self, id_paquete: int, id_ruta: int, id_vehiculo: int) -> AsignacionRealizada:
        """Recibe ids ya validados como enteros positivos."""
        # 1. Paquete, ruta y vehículo registrados (404) y reglas (409).
        try:
            paquete = self._paquetes.obtener_por_id(id_paquete)
            ruta = self._rutas.obtener_por_id(id_ruta)
            vehiculo = self._vehiculos.obtener_por_id(id_vehiculo)
            ya_vinculado = any(
                v.vigente and v.id_vehiculo == id_vehiculo
                for v in self._vinculos.listar_por_paquete(id_paquete)
            )
        except Exception as error:
            raise self._persistencia() from error

        if paquete is None:
            raise PaqueteNoEncontradoError()
        if paquete.estado != ESTADO_BORRADOR:
            raise PaqueteNoEditableError()
        if ruta is None:
            raise RutaNoEncontradaError()
        if vehiculo is None:
            raise VehiculoNoEncontradoError()
        if vehiculo.estado != ESTADO_VEHICULO_ACTIVO:
            raise VehiculoInactivoError()
        if vehiculo.capacidad < paquete.cupo_maximo:
            raise CapacidadInsuficienteError(vehiculo.capacidad, paquete.cupo_maximo)
        if ya_vinculado:
            raise VinculoDuplicadoError()

        # 2. API_INT_DispoVehiculo: ¿el vehículo está libre en esas fechas? (409)
        try:
            disponible = self._disponibilidad.esta_disponible(
                id_vehiculo, paquete.fecha_inicio, paquete.fecha_fin
            )
        except Exception as error:
            raise self._persistencia() from error
        if not disponible:
            raise VehiculoNoDisponibleError()

        # 3. Registro del vínculo.
        try:
            vinculo = self._vinculos.crear(
                VinculoTransporte(
                    id_vinculo=0,
                    id_paquete=paquete.id_paquete,
                    id_ruta=ruta.id_ruta,
                    id_vehiculo=vehiculo.id_vehiculo,
                    fecha_inicio=paquete.fecha_inicio,
                    fecha_fin=paquete.fecha_fin,
                    estado_vinculo=ESTADO_VINCULO_ASIGNADO,
                )
            )
        except (VinculoDuplicadoError, VehiculoNoDisponibleError):
            raise  # otra solicitud simultánea ganó el vehículo
        except Exception as error:
            raise self._persistencia() from error

        return AsignacionRealizada(vinculo=vinculo, vehiculo=vehiculo)

    def _persistencia(self) -> PersistenciaVinculoError:
        return PersistenciaVinculoError(self._mensaje_persistencia)
