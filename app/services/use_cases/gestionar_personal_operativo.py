"""NEW-04: el administrador registra conductores y guías y los activa o
desactiva; a quien está INACTIVO no se le asignan vehículos (HU-22) ni tours."""

import re
import secrets
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from app.domain.entities.personal_operativo import (
    ESTADO_PERSONAL_ACTIVO,
    ESTADO_PERSONAL_INACTIVO,
    ESTADOS_PERSONAL,
    ROL_PERSONAL_CONDUCTOR,
    ROL_USUARIO_POR_PERSONAL,
    ROLES_PERSONAL,
    PersonalOperativo,
)
from app.domain.entities.usuario import Usuario
from app.domain.exceptions.personal_operativo import (
    DatosPersonalInvalidosError,
    PersistenciaPersonalError,
    PersonalConAsignacionesFuturasError,
    PersonalDuplicadoError,
    PersonalNoEncontradoError,
)
from app.domain.exceptions.usuarios import CorreoDuplicadoError, DocumentoDuplicadoError
from app.domain.interfaces.asignacion_conductor import AsignacionConductorRepository
from app.domain.interfaces.huesped import HuespedRepository
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository
from app.domain.interfaces.personal_operativo import PersonalOperativoRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.domain.models.personal_operativo import (
    MENSAJE_ESTADO_PERSONAL,
    MENSAJE_PERSONAL_REGISTRADO,
    PersonalOperativoData,
    PersonalOperativoResponse,
    RegistrarPersonalCreate,
)
from app.services.security.passwords import hash_password
from app.services.use_cases.actualizar_estado_vehiculo import ahora_en_colombia


TIPO_DOCUMENTO_PERSONAL = "CC"
LONGITUD_MAXIMA_NOMBRE = 100
_DOCUMENTO = re.compile(r"^[0-9]{5,15}$")
_TELEFONO = re.compile(r"^\+?[0-9]{7,15}$")
_LICENCIA = re.compile(r"^[A-Za-z0-9-]{3,20}$")
_NOMBRE = re.compile(r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+$")
_CORREO = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)


class RegistrarPersonalOperativoUseCase:
    def __init__(
        self,
        usuarios: UsuarioRepository,
        personal: PersonalOperativoRepository,
        ahora: Callable[[], datetime] = ahora_en_colombia,
        hashear: Callable[[str], str] = hash_password,
    ) -> None:
        self._usuarios = usuarios
        self._personal = personal
        self._ahora = ahora
        self._hashear = hashear

    def ejecutar(self, datos: RegistrarPersonalCreate) -> PersonalOperativoResponse:
        # 1. Formato (400).
        documento = _validar(datos.documento, "documento", _DOCUMENTO, "El documento debe tener entre 5 y 15 dígitos")
        nombre = _validar_nombre(datos.nombre)
        correo = _validar(datos.correo, "correo", _CORREO, "El correo no tiene un formato válido").casefold()
        telefono = _validar(datos.telefono, "teléfono", _TELEFONO, "El teléfono debe tener entre 7 y 15 dígitos")
        rol = _validar_rol(datos.rol)
        licencia = _validar_licencia(datos.licencia_conduccion, rol)

        try:
            # 2. Usuario con el rol: el repositorio revisa documento y correo de forma atómica (409).
            ahora = self._ahora()
            usuario = self._usuarios.registrar(
                Usuario(
                    id=0,
                    tipo_documento=TIPO_DOCUMENTO_PERSONAL,
                    numero_documento=documento,
                    nombres=nombre,
                    apellidos="",
                    correo=correo,
                    telefono=telefono,
                    # Pendiente de la historia: cómo recibe su contraseña inicial.
                    # Mientras tanto, una clave aleatoria que nadie conoce.
                    password_hash=self._hashear(secrets.token_urlsafe(32)),
                    rol=ROL_USUARIO_POR_PERSONAL[rol],
                    estado=ESTADO_PERSONAL_ACTIVO,
                    acepta_tratamiento_datos=True,
                    fecha_aceptacion_datos=ahora,
                    intentos_fallidos=0,
                    bloqueado_hasta=None,
                    creado_en=ahora,
                )
            )
            personal = self._personal.registrar(
                PersonalOperativo(0, usuario.id, nombre, rol, licencia, ESTADO_PERSONAL_ACTIVO)
            )
        except (CorreoDuplicadoError, DocumentoDuplicadoError) as error:
            raise PersonalDuplicadoError() from error
        except Exception as error:
            raise PersistenciaPersonalError() from error

        return PersonalOperativoResponse(MENSAJE_PERSONAL_REGISTRADO, _data(personal))


class CambiarEstadoPersonalUseCase:
    """ACTIVO <-> INACTIVO. No desactiva a quien tiene asignaciones futuras (409)."""

    def __init__(
        self,
        personal: PersonalOperativoRepository,
        usuarios: UsuarioRepository,
        asignaciones: AsignacionConductorRepository,
        huespedes: HuespedRepository,
        paquetes: PaqueteTuristicoRepository,
        hoy: Callable[[], date] = lambda: ahora_en_colombia().date(),
    ) -> None:
        self._personal = personal
        self._usuarios = usuarios
        self._asignaciones = asignaciones
        self._huespedes = huespedes
        self._paquetes = paquetes
        self._hoy = hoy

    def ejecutar(self, id_personal: int | str, estado: Any) -> PersonalOperativoResponse:
        id_validado = _validar_id_personal(id_personal)
        nuevo = _validar_estado(estado)
        try:
            personal = self._personal.obtener(id_validado)
            if personal is None:
                raise PersonalNoEncontradoError()
            if nuevo == ESTADO_PERSONAL_INACTIVO and personal.estado != ESTADO_PERSONAL_INACTIVO:
                futuras = self._asignaciones_futuras(personal)
                if futuras:
                    raise PersonalConAsignacionesFuturasError("; ".join(futuras))
            actualizado = self._personal.actualizar_estado(id_validado, nuevo)
            # El usuario lleva el mismo estado: HU-22 solo asigna conductores ACTIVOS.
            self._usuarios.actualizar_estado(personal.id_usuario, nuevo)
        except (PersonalNoEncontradoError, PersonalConAsignacionesFuturasError):
            raise
        except Exception as error:
            raise PersistenciaPersonalError("No fue posible actualizar el estado del personal operativo") from error

        return PersonalOperativoResponse(MENSAJE_ESTADO_PERSONAL, _data(actualizado))

    def _asignaciones_futuras(self, personal: PersonalOperativo) -> list[str]:
        """Asignaciones que terminan hoy o después."""
        hoy = self._hoy()
        if personal.rol == ROL_PERSONAL_CONDUCTOR:
            return [
                f"vehículo {a.id_vehiculo} del {a.fecha_inicio.isoformat()} al {a.fecha_fin.isoformat()}"
                for a in sorted(self._asignaciones.listar_por_conductor(personal.id_usuario), key=lambda a: a.fecha_inicio)
                if a.fecha_fin >= hoy
            ]
        tours: list[str] = []
        for id_paquete in sorted({h.id_paquete for h in self._huespedes.listar_por_guia(personal.id_usuario)}):
            paquete = self._paquetes.obtener_por_id(id_paquete)
            if paquete is not None and paquete.fecha_fin >= hoy:
                tours.append(f"tour del paquete {id_paquete} del {paquete.fecha_inicio.isoformat()} al {paquete.fecha_fin.isoformat()}")
        return tours


def _data(personal: PersonalOperativo) -> PersonalOperativoData:
    return PersonalOperativoData(
        personal.id_personal, personal.id_usuario, personal.nombre, personal.rol, personal.estado
    )


def _validar(valor: Any, campo: str, patron: re.Pattern, mensaje: str) -> str:
    if valor is not None and not isinstance(valor, str):
        raise DatosPersonalInvalidosError(mensaje)
    texto = valor.strip() if valor else ""
    if not texto:
        raise DatosPersonalInvalidosError(f"Debe indicar el {campo}")
    if not patron.match(texto):
        raise DatosPersonalInvalidosError(mensaje)
    return texto


def _validar_nombre(nombre: Any) -> str:
    texto = " ".join(nombre.split()) if isinstance(nombre, str) else ""
    if not texto:
        raise DatosPersonalInvalidosError("Debe indicar el nombre")
    if len(texto) > LONGITUD_MAXIMA_NOMBRE or not _NOMBRE.match(texto):
        raise DatosPersonalInvalidosError(
            f"El nombre solo puede tener letras y espacios (máximo {LONGITUD_MAXIMA_NOMBRE} caracteres)"
        )
    return texto


def _validar_rol(rol: Any) -> str:
    codigo = rol.strip().upper() if isinstance(rol, str) else ""
    if not codigo:
        raise DatosPersonalInvalidosError("Debe indicar el rol")
    if codigo not in ROLES_PERSONAL:
        raise DatosPersonalInvalidosError("El rol debe ser CONDUCTOR o GUIA")
    return codigo


def _validar_licencia(licencia: Any, rol: str) -> str | None:
    texto = licencia.strip() if isinstance(licencia, str) else ""
    if not texto:
        if rol == ROL_PERSONAL_CONDUCTOR:
            raise DatosPersonalInvalidosError("Los conductores deben registrar la licencia de conducción")
        return None
    if not _LICENCIA.match(texto):
        raise DatosPersonalInvalidosError(
            "La licencia de conducción debe tener entre 3 y 20 letras, números o guiones"
        )
    return texto.upper()


def _validar_estado(estado: Any) -> str:
    codigo = estado.strip().upper() if isinstance(estado, str) else ""
    if not codigo:
        raise DatosPersonalInvalidosError("Debe indicar el estado")
    if codigo not in ESTADOS_PERSONAL:
        raise DatosPersonalInvalidosError("El estado debe ser ACTIVO o INACTIVO")
    return codigo


def _validar_id_personal(id_personal: int | str) -> int:
    if isinstance(id_personal, str):
        texto = id_personal.strip()
        id_personal = int(texto) if texto.isascii() and texto.isdigit() else 0
    if isinstance(id_personal, bool) or not isinstance(id_personal, int) or id_personal <= 0:
        raise DatosPersonalInvalidosError("El identificador del personal no es válido")
    return id_personal
