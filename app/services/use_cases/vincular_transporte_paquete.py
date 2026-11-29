"""HU-47: vincula una ruta y un vehículo a un paquete en BORRADOR."""

from app.domain.entities.paquete_turistico import ESTADO_BORRADOR
from app.domain.entities.ruta_transporte import ESTADO_VEHICULO_ACTIVO
from app.domain.entities.vinculo_transporte import (
    ESTADO_VINCULO_ASIGNADO,
    VinculoTransporte,
)
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.vinculo_transporte import (
    CapacidadInsuficienteError,
    DatosVinculoInvalidosError,
    IdentificadorPaqueteInvalidoError,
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
from app.domain.models.vinculo_transporte import (
    MENSAJE_TRANSPORTE_VINCULADO,
    VincularTransporteCreate,
    VinculoTransporteData,
    VinculoTransporteResponse,
)


class VincularTransportePaqueteUseCase:
    def __init__(
        self,
        paquetes: PaqueteTuristicoRepository,
        rutas: RutaTransporteRepository,
        vehiculos: VehiculoRepository,
        vinculos: VinculoTransporteRepository,
        disponibilidad: DisponibilidadVehiculoService,
    ) -> None:
        self._paquetes = paquetes
        self._rutas = rutas
        self._vehiculos = vehiculos
        self._vinculos = vinculos
        self._disponibilidad = disponibilidad

    def ejecutar(
        self, id_paquete: int | str, datos: VincularTransporteCreate
    ) -> VinculoTransporteResponse:
        # 1. Datos de la solicitud (400).
        id_paquete = _validar_id_paquete(id_paquete)
        id_ruta, id_vehiculo = _validar_cuerpo(datos)

        # 2. Paquete, ruta y vehículo registrados (404 / 409).
        try:
            paquete = self._paquetes.obtener_por_id(id_paquete)
            ruta = self._rutas.obtener_por_id(id_ruta)
            vehiculo = self._vehiculos.obtener_por_id(id_vehiculo)
            ya_vinculado = any(
                v.vigente and v.id_vehiculo == id_vehiculo
                for v in self._vinculos.listar_por_paquete(id_paquete)
            )
        except Exception as error:
            raise PersistenciaVinculoError() from error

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

        # 3. API_INT_DispoVehiculo: ¿el vehículo está libre en esas fechas? (409)
        try:
            disponible = self._disponibilidad.esta_disponible(
                id_vehiculo, paquete.fecha_inicio, paquete.fecha_fin
            )
        except Exception as error:
            raise PersistenciaVinculoError() from error
        if not disponible:
            raise VehiculoNoDisponibleError()

        # 4. Registro del vínculo.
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
            raise PersistenciaVinculoError() from error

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


def _validar_id_paquete(id_paquete: int | str) -> int:
    if isinstance(id_paquete, bool):
        raise IdentificadorPaqueteInvalidoError()
    if isinstance(id_paquete, str):
        texto = id_paquete.strip()
        if not texto.isascii() or not texto.isdigit():
            raise IdentificadorPaqueteInvalidoError()
        id_paquete = int(texto)
    if not isinstance(id_paquete, int) or id_paquete <= 0:
        raise IdentificadorPaqueteInvalidoError()
    return id_paquete


def _validar_cuerpo(datos: VincularTransporteCreate) -> tuple[int, int]:
    if datos.id_ruta is None or datos.id_vehiculo is None:
        raise DatosVinculoInvalidosError("Debe indicar la ruta y el vehículo a vincular")
    for valor in (datos.id_ruta, datos.id_vehiculo):
        if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
            raise DatosVinculoInvalidosError(
                "Los identificadores de la ruta y del vehículo deben ser enteros positivos"
            )
    return datos.id_ruta, datos.id_vehiculo
