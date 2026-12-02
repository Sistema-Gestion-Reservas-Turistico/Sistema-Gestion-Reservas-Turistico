"""HU-22: asigna un conductor activo a un vehículo activo por un rango de fechas."""

import re
from datetime import date

from app.domain.entities.asignacion_conductor import (
    ESTADO_ASIGNACION_CONDUCTOR,
    AsignacionConductor,
)
from app.domain.entities.ruta_transporte import ESTADO_VEHICULO_ACTIVO
from app.domain.exceptions.asignacion_conductor import (
    ConductorNoEncontradoError,
    ConflictoAsignacionConductorError,
    DatosAsignacionConductorInvalidosError,
    PersistenciaAsignacionConductorError,
    VehiculoNoActivoError,
)
from app.domain.exceptions.vinculo_transporte import VehiculoNoEncontradoError
from app.domain.interfaces.asignacion_conductor import AsignacionConductorRepository
from app.domain.interfaces.ruta_transporte import VehiculoRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.domain.models.asignacion_conductor import (
    MENSAJE_CONDUCTOR_ASIGNADO,
    AsignacionConductorData,
    AsignacionConductorResponse,
    AsignarConductorCreate,
)


ROL_CONDUCTOR = "Conductor"
ESTADO_USUARIO_ACTIVO = "ACTIVO"
_FORMATO_FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class AsignarConductorVehiculoUseCase:
    def __init__(
        self,
        vehiculos: VehiculoRepository,
        usuarios: UsuarioRepository,
        asignaciones: AsignacionConductorRepository,
    ) -> None:
        self._vehiculos = vehiculos
        self._usuarios = usuarios
        self._asignaciones = asignaciones

    def ejecutar(
        self, id_vehiculo: int | str, datos: AsignarConductorCreate
    ) -> AsignacionConductorResponse:
        # 1. Formato de la solicitud (400).
        id_vehiculo = _validar_id_vehiculo(id_vehiculo)
        id_conductor = _validar_id_conductor(datos.id_conductor)
        inicio, fin = _validar_fechas(datos.fecha_inicio, datos.fecha_fin)

        # 2. Vehículo existente (404) y ACTIVO (409); conductor activo (404).
        try:
            vehiculo = self._vehiculos.obtener_por_id(id_vehiculo)
            conductor = self._usuarios.buscar_por_id(id_conductor)
        except Exception as error:
            raise PersistenciaAsignacionConductorError() from error
        if vehiculo is None:
            raise VehiculoNoEncontradoError()
        if vehiculo.estado != ESTADO_VEHICULO_ACTIVO:
            raise VehiculoNoActivoError()
        if (
            conductor is None
            or conductor.rol != ROL_CONDUCTOR
            or conductor.estado != ESTADO_USUARIO_ACTIVO
        ):
            raise ConductorNoEncontradoError()

        # 3. Registro: el repositorio revisa los cruces de forma atómica (409).
        try:
            asignacion = self._asignaciones.registrar(
                AsignacionConductor(
                    id_asignacion=0,
                    id_vehiculo=vehiculo.id_vehiculo,
                    id_conductor=conductor.id,
                    fecha_inicio=inicio,
                    fecha_fin=fin,
                    estado_asignacion=ESTADO_ASIGNACION_CONDUCTOR,
                )
            )
        except ConflictoAsignacionConductorError:
            raise
        except Exception as error:
            raise PersistenciaAsignacionConductorError() from error

        return AsignacionConductorResponse(
            mensaje=MENSAJE_CONDUCTOR_ASIGNADO,
            data=AsignacionConductorData(
                id_vehiculo=vehiculo.id_vehiculo,
                placa=vehiculo.placa,
                id_conductor=conductor.id,
                nombre_conductor=" ".join(f"{conductor.nombres} {conductor.apellidos}".split()),
                fecha_inicio=asignacion.fecha_inicio.isoformat(),
                fecha_fin=asignacion.fecha_fin.isoformat(),
                estado_asignacion=asignacion.estado_asignacion,
            ),
        )


def _entero_positivo(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool) and valor > 0


def _validar_id_vehiculo(id_vehiculo: int | str) -> int:
    if isinstance(id_vehiculo, str):
        texto = id_vehiculo.strip()
        id_vehiculo = int(texto) if texto.isascii() and texto.isdigit() else 0
    if not _entero_positivo(id_vehiculo):
        raise DatosAsignacionConductorInvalidosError("El identificador del vehículo no es válido")
    return id_vehiculo


def _validar_id_conductor(id_conductor: int | None) -> int:
    if id_conductor is None:
        raise DatosAsignacionConductorInvalidosError("Debe indicar el conductor a asignar")
    if not _entero_positivo(id_conductor):
        raise DatosAsignacionConductorInvalidosError(
            "El identificador del conductor debe ser un entero positivo"
        )
    return id_conductor


def _validar_fechas(fecha_inicio: str | None, fecha_fin: str | None) -> tuple[date, date]:
    if not (fecha_inicio or "").strip() or not (fecha_fin or "").strip():
        raise DatosAsignacionConductorInvalidosError(
            "Debe indicar la fecha de inicio y la fecha de fin"
        )
    inicio = _convertir_fecha(fecha_inicio, "inicio")
    fin = _convertir_fecha(fecha_fin, "fin")
    if fin < inicio:
        raise DatosAsignacionConductorInvalidosError(
            "La fecha de fin no puede ser anterior a la fecha de inicio"
        )
    return inicio, fin


def _convertir_fecha(valor: str, nombre: str) -> date:
    texto = valor.strip()
    try:
        if not _FORMATO_FECHA.match(texto):
            raise ValueError(texto)
        return date.fromisoformat(texto)
    except ValueError as error:
        raise DatosAsignacionConductorInvalidosError(
            f"La fecha de {nombre} debe tener el formato YYYY-MM-DD"
        ) from error
