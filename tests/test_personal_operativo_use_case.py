from datetime import date, datetime

import pytest

from app.domain.entities.asignacion_conductor import AsignacionConductor
from app.domain.entities.huesped import Huesped
from app.domain.entities.paquete_turistico import ESTADO_PUBLICADO, PaqueteTuristico
from app.domain.exceptions.personal_operativo import (
    DatosPersonalInvalidosError,
    PersistenciaPersonalError,
    PersonalConAsignacionesFuturasError,
    PersonalDuplicadoError,
    PersonalNoEncontradoError,
)
from app.domain.models.personal_operativo import RegistrarPersonalCreate
from app.repositories.adapters.in_memory_asignacion_conductor_repository import InMemoryAsignacionConductorRepository
from app.repositories.adapters.in_memory_huesped_repository import InMemoryHuespedRepository
from app.repositories.adapters.in_memory_paquete_turistico_repository import InMemoryPaqueteTuristicoRepository
from app.repositories.adapters.in_memory_personal_operativo_repository import InMemoryPersonalOperativoRepository
from app.repositories.adapters.in_memory_usuario_repository import InMemoryUsuarioRepository
from app.services.use_cases.actualizar_estado_vehiculo import ZONA_HORARIA_COLOMBIA
from app.services.use_cases.gestionar_personal_operativo import (
    CambiarEstadoPersonalUseCase,
    RegistrarPersonalOperativoUseCase,
)


HOY = date(2026, 12, 1)
CONDUCTOR = {
    "documento": "80123456",
    "nombre": "Carlos Rojas",
    "correo": "carlos.rojas@correo.com",
    "telefono": "3104567890",
    "rol": "CONDUCTOR",
    "licencia_conduccion": "C2-8801",
}
GUIA = {**CONDUCTOR, "documento": "52111222", "nombre": "Ana Pérez", "correo": "ana@correo.com", "rol": "GUIA", "licencia_conduccion": None}


class Repos:
    def __init__(self) -> None:
        self.usuarios = InMemoryUsuarioRepository()
        self.personal = InMemoryPersonalOperativoRepository()
        self.asignaciones = InMemoryAsignacionConductorRepository()
        self.huespedes = InMemoryHuespedRepository()
        self.paquetes = InMemoryPaqueteTuristicoRepository()

    def registrar(self, **cambios):
        caso = RegistrarPersonalOperativoUseCase(
            self.usuarios, self.personal, lambda: datetime(2026, 12, 1, tzinfo=ZONA_HORARIA_COLOMBIA), lambda clave: "hash"
        )
        return caso.ejecutar(RegistrarPersonalCreate(**{**CONDUCTOR, **cambios}))

    def cambiar(self, id_personal, estado):
        caso = CambiarEstadoPersonalUseCase(
            self.personal, self.usuarios, self.asignaciones, self.huespedes, self.paquetes, lambda: HOY
        )
        return caso.ejecutar(id_personal, estado)


@pytest.fixture
def repos() -> Repos:
    return Repos()


# ── Registro y roles permitidos ─────────────────────────────────────────


def test_registra_un_conductor_activo(repos) -> None:
    respuesta = repos.registrar()
    data = respuesta.data
    assert respuesta.mensaje == "Personal operativo registrado exitosamente"
    assert (data.id_personal, data.id_usuario, data.nombre, data.rol, data.estado) == (1, 1, "Carlos Rojas", "CONDUCTOR", "ACTIVO")
    usuario = repos.usuarios.buscar_por_id(1)
    assert (usuario.rol, usuario.estado, usuario.numero_documento, usuario.correo) == ("Conductor", "ACTIVO", "80123456", "carlos.rojas@correo.com")
    assert repos.personal.obtener(1).licencia_conduccion == "C2-8801"


def test_registra_un_guia_sin_licencia(repos) -> None:
    data = repos.registrar(**GUIA).data
    assert (data.rol, repos.usuarios.buscar_por_id(data.id_usuario).rol) == ("GUIA", "Guía")


@pytest.mark.parametrize("rol", ["ADMINISTRADOR", "Cliente", "conductores"])
def test_rol_no_permitido(repos, rol) -> None:
    with pytest.raises(DatosPersonalInvalidosError, match="El rol debe ser CONDUCTOR o GUIA"):
        repos.registrar(rol=rol)


def test_rol_en_minusculas_se_acepta(repos) -> None:
    assert repos.registrar(rol="guia", licencia_conduccion=None).data.rol == "GUIA"


# ── Licencia obligatoria para conductores ───────────────────────────────


@pytest.mark.parametrize("licencia", [None, "", "   "])
def test_conductor_sin_licencia(repos, licencia) -> None:
    with pytest.raises(DatosPersonalInvalidosError, match="Los conductores deben registrar la licencia de conducción"):
        repos.registrar(licencia_conduccion=licencia)


def test_licencia_con_formato_invalido(repos) -> None:
    with pytest.raises(DatosPersonalInvalidosError, match="entre 3 y 20 letras"):
        repos.registrar(licencia_conduccion="C2 88/01")


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"documento": None}, "Debe indicar el documento"),
        ({"documento": "80.123.456"}, "El documento debe tener entre 5 y 15 dígitos"),
        ({"nombre": " "}, "Debe indicar el nombre"),
        ({"nombre": "Carlos 2"}, "El nombre solo puede tener letras"),
        ({"correo": "carlos@"}, "El correo no tiene un formato válido"),
        ({"telefono": None}, "Debe indicar el teléfono"),
        ({"telefono": "310-456"}, "El teléfono debe tener entre 7 y 15 dígitos"),
        ({"rol": None}, "Debe indicar el rol"),
    ],
)
def test_datos_invalidos(repos, cambios, mensaje) -> None:
    with pytest.raises(DatosPersonalInvalidosError, match=mensaje):
        repos.registrar(**cambios)


# ── Unicidad de documento y correo ──────────────────────────────────────


@pytest.mark.parametrize(
    "cambios",
    [{"correo": "otro@correo.com"}, {"documento": "99999999"}, {"documento": "99999999", "correo": "CARLOS.ROJAS@correo.com"}],
)
def test_documento_o_correo_repetido(repos, cambios) -> None:
    repos.registrar()
    with pytest.raises(PersonalDuplicadoError, match="Ya existe una persona con el documento o el correo indicado"):
        repos.registrar(**cambios)
    assert repos.personal.obtener(2) is None


def test_falla_de_base_de_datos(repos) -> None:
    class Caido(InMemoryPersonalOperativoRepository):
        def registrar(self, personal):
            raise ConnectionError("BD no disponible")

    repos.personal = Caido()
    with pytest.raises(PersistenciaPersonalError, match="No fue posible registrar al personal operativo"):
        repos.registrar()


# ── Activar y desactivar ────────────────────────────────────────────────


def test_desactivar_y_reactivar(repos) -> None:
    repos.registrar()
    respuesta = repos.cambiar(1, "INACTIVO")
    assert (respuesta.mensaje, respuesta.data.estado) == ("Estado del personal operativo actualizado exitosamente", "INACTIVO")
    assert repos.usuarios.buscar_por_id(1).estado == "INACTIVO"
    assert repos.cambiar("1", "activo").data.estado == "ACTIVO"
    assert repos.usuarios.buscar_por_id(1).estado == "ACTIVO"


def test_conductor_con_asignacion_futura_no_se_desactiva(repos) -> None:
    repos.registrar()
    repos.asignaciones.registrar(AsignacionConductor(0, 1, 1, date(2026, 12, 1), date(2026, 12, 5)))
    with pytest.raises(PersonalConAsignacionesFuturasError, match=r"vehículo 1 del 2026-12-01 al 2026-12-05\); reasígnelas"):
        repos.cambiar(1, "INACTIVO")
    assert repos.personal.obtener(1).estado == "ACTIVO"


def test_asignacion_pasada_no_impide_desactivar(repos) -> None:
    repos.registrar()
    repos.asignaciones.registrar(AsignacionConductor(0, 1, 1, date(2026, 11, 1), date(2026, 11, 30)))
    assert repos.cambiar(1, "INACTIVO").data.estado == "INACTIVO"


def test_guia_con_tour_futuro_no_se_desactiva(repos) -> None:
    repos.registrar(**GUIA)
    repos.paquetes.crear_si_no_existe(PaqueteTuristico(
        301, "Cocora", "d", 15, "AVENTURA", "MEDIO", date(2027, 4, 9), date(2027, 4, 12), 20, "", ESTADO_PUBLICADO,
    ))
    repos.huespedes.crear_si_no_existe(Huesped(7001, "Laura", 301, id_guia=1))
    with pytest.raises(PersonalConAsignacionesFuturasError, match="tour del paquete 301"):
        repos.cambiar(1, "INACTIVO")


def test_activar_no_revisa_asignaciones(repos) -> None:
    repos.registrar()
    repos.cambiar(1, "INACTIVO")
    repos.asignaciones.registrar(AsignacionConductor(0, 1, 1, date(2026, 12, 1), date(2026, 12, 5)))
    assert repos.cambiar(1, "ACTIVO").data.estado == "ACTIVO"


@pytest.mark.parametrize(("estado", "mensaje"), [(None, "Debe indicar el estado"), ("SUSPENDIDO", "El estado debe ser ACTIVO o INACTIVO")])
def test_estado_invalido(repos, estado, mensaje) -> None:
    with pytest.raises(DatosPersonalInvalidosError, match=mensaje):
        repos.cambiar(1, estado)


def test_personal_inexistente(repos) -> None:
    with pytest.raises(PersonalNoEncontradoError):
        repos.cambiar(99, "INACTIVO")
