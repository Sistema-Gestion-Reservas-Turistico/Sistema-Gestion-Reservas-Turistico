from datetime import date, datetime

import pytest

from app.domain.entities.ruta_transporte import Vehiculo
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.estado_vehiculo import (
    DatosEstadoVehiculoInvalidosError,
    PersistenciaEstadoVehiculoError,
    VehiculoAjenoError,
    VehiculoConViajesProgramadosError,
)
from app.domain.exceptions.vinculo_transporte import VehiculoNoEncontradoError
from app.domain.models.estado_vehiculo import CambiarEstadoVehiculoCreate
from app.repositories.adapters.disponibilidad_vehiculo_interna import (
    DisponibilidadVehiculoInterna,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.use_cases.actualizar_estado_vehiculo import (
    ZONA_HORARIA_COLOMBIA,
    ActualizarEstadoVehiculoUseCase,
    ahora_en_colombia,
)


AHORA = datetime(2026, 10, 25, 14, 30, tzinfo=ZONA_HORARIA_COLOMBIA)
CONDUCTOR = 7
OTRO_CONDUCTOR = 8
INACTIVAR = CambiarEstadoVehiculoCreate(estado="INACTIVO", motivo="Mantenimiento preventivo")


def vinculo(id_vinculo, inicio, fin, estado="ASIGNADO") -> VinculoTransporte:
    return VinculoTransporte(id_vinculo, 300 + id_vinculo, 44, 18, inicio, fin, estado)


@pytest.fixture
def vehiculos() -> InMemoryVehiculoRepository:
    repo = InMemoryVehiculoRepository()
    repo.crear_si_no_existe(Vehiculo(18, "ABC123", id_conductor=CONDUCTOR, capacidad=35))
    repo.crear_si_no_existe(Vehiculo(19, "OFF001", id_conductor=CONDUCTOR, capacidad=35, estado="INACTIVO"))
    repo.crear_si_no_existe(Vehiculo(20, "OTR001", id_conductor=OTRO_CONDUCTOR, capacidad=35))
    repo.crear_si_no_existe(Vehiculo(21, "SIN001", capacidad=35))  # sin conductor
    return repo


@pytest.fixture
def vinculos() -> InMemoryVinculoTransporteRepository:
    return InMemoryVinculoTransporteRepository()


@pytest.fixture
def caso(vehiculos, vinculos) -> ActualizarEstadoVehiculoUseCase:
    return ActualizarEstadoVehiculoUseCase(vehiculos, vinculos, ahora=lambda: AHORA)


# ── Cambio entre ACTIVO e INACTIVO ──────────────────────────────────────


def test_inactiva_el_vehiculo(caso, vehiculos) -> None:
    respuesta = caso.ejecutar(18, CONDUCTOR, INACTIVAR)

    assert respuesta.mensaje == "Estado del vehículo actualizado exitosamente"
    data = respuesta.data
    assert (data.id_vehiculo, data.placa, data.estado) == (18, "ABC123", "INACTIVO")
    assert data.motivo == "Mantenimiento preventivo"
    assert data.fecha_actualizacion == "2026-10-25T14:30:00-05:00"
    assert vehiculos.obtener_por_id(18).estado == "INACTIVO"


def test_activa_el_vehiculo_sin_motivo(caso) -> None:
    data = caso.ejecutar("19", CONDUCTOR, CambiarEstadoVehiculoCreate(estado="ACTIVO")).data
    assert (data.estado, data.motivo) == ("ACTIVO", None)


def test_ida_y_vuelta(caso) -> None:
    caso.ejecutar(18, CONDUCTOR, INACTIVAR)
    data = caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate("ACTIVO", "Listo")).data
    assert (data.estado, data.motivo) == ("ACTIVO", "Listo")


def test_normaliza_estado_y_motivo(caso) -> None:
    data = caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate(" inactivo ", "  Cambio   de llantas ")).data
    assert (data.estado, data.motivo) == ("INACTIVO", "Cambio de llantas")


def test_mismo_estado_responde_sin_cambios(caso, vehiculos) -> None:
    caso.ejecutar(18, CONDUCTOR, INACTIVAR)
    respuesta = caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate("INACTIVO", "Otro motivo"))

    assert respuesta.success is True
    assert respuesta.mensaje == "El vehículo ya se encontraba en el estado solicitado (sin cambios)"
    assert respuesta.data.motivo == "Mantenimiento preventivo"  # no se sobrescribe


def test_sin_cambios_no_escribe_en_la_bd(caso, vehiculos) -> None:
    def caer(*_):
        raise ConnectionError("no debería llamarse")
    vehiculos.actualizar_estado = caer
    assert caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate("ACTIVO")).data.fecha_actualizacion is None


def test_la_fecha_usa_la_hora_de_colombia() -> None:
    assert ahora_en_colombia().utcoffset().total_seconds() == -5 * 3600


# ── Propiedad del vehículo ──────────────────────────────────────────────


@pytest.mark.parametrize("id_vehiculo", [20, 21])
def test_vehiculo_ajeno_o_sin_conductor(caso, vehiculos, id_vehiculo) -> None:
    with pytest.raises(VehiculoAjenoError, match="^El vehículo no está asignado al conductor autenticado$"):
        caso.ejecutar(id_vehiculo, CONDUCTOR, INACTIVAR)
    assert vehiculos.obtener_por_id(id_vehiculo).estado == "ACTIVO"


def test_vehiculo_inexistente(caso) -> None:
    with pytest.raises(VehiculoNoEncontradoError):
        caso.ejecutar(999, CONDUCTOR, INACTIVAR)


# ── Bloqueo por viajes programados ──────────────────────────────────────


def test_con_viaje_programado_no_se_inactiva(caso, vinculos, vehiculos) -> None:
    vinculos.crear(vinculo(1, date(2027, 2, 5), date(2027, 2, 8)))
    with pytest.raises(
        VehiculoConViajesProgramadosError,
        match="^El vehículo tiene viajes programados y no puede inactivarse$",
    ):
        caso.ejecutar(18, CONDUCTOR, INACTIVAR)
    assert vehiculos.obtener_por_id(18).estado == "ACTIVO"


def test_viaje_en_curso_hoy_bloquea(caso, vinculos) -> None:
    vinculos.crear(vinculo(1, date(2026, 10, 23), date(2026, 10, 25)))
    with pytest.raises(VehiculoConViajesProgramadosError):
        caso.ejecutar(18, CONDUCTOR, INACTIVAR)


def test_viajes_terminados_no_bloquean(caso, vinculos) -> None:
    vinculos.crear(vinculo(1, date(2026, 10, 1), date(2026, 10, 24)))
    assert caso.ejecutar(18, CONDUCTOR, INACTIVAR).data.estado == "INACTIVO"


def test_viajes_programados_no_impiden_activar(vehiculos, vinculos) -> None:
    vinculos.crear(VinculoTransporte(1, 301, 44, 19, date(2027, 2, 5), date(2027, 2, 8)))
    caso = ActualizarEstadoVehiculoUseCase(vehiculos, vinculos, ahora=lambda: AHORA)
    assert caso.ejecutar(19, CONDUCTOR, CambiarEstadoVehiculoCreate("ACTIVO")).data.estado == "ACTIVO"


# ── Un vehículo INACTIVO no está disponible (API_INT_DispoVehiculo) ─────


def test_inactivo_no_aparece_disponible(caso, vehiculos, vinculos) -> None:
    dispo = DisponibilidadVehiculoInterna(vinculos, vehiculos)
    fechas = (date(2027, 2, 5), date(2027, 2, 8))
    assert dispo.esta_disponible(18, *fechas) is True

    caso.ejecutar(18, CONDUCTOR, INACTIVAR)
    assert dispo.esta_disponible(18, *fechas) is False

    caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate("ACTIVO"))
    assert dispo.esta_disponible(18, *fechas) is True


def test_vehiculo_inexistente_no_esta_disponible(vehiculos, vinculos) -> None:
    assert DisponibilidadVehiculoInterna(vinculos, vehiculos).esta_disponible(
        999, date(2027, 1, 1), date(2027, 1, 2)
    ) is False


# ── 400 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("estado", ["ROTO", "", None, "DISPONIBLE", 5])
def test_estado_invalido(caso, estado) -> None:
    with pytest.raises(DatosEstadoVehiculoInvalidosError, match="^El estado debe ser ACTIVO o INACTIVO$"):
        caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate(estado=estado))


@pytest.mark.parametrize("id_vehiculo", ["abc", "0", "-1", 0, True])
def test_identificador_invalido(caso, id_vehiculo) -> None:
    with pytest.raises(DatosEstadoVehiculoInvalidosError, match="^El identificador del vehículo no es válido$"):
        caso.ejecutar(id_vehiculo, CONDUCTOR, INACTIVAR)


def test_motivo_demasiado_largo(caso) -> None:
    with pytest.raises(DatosEstadoVehiculoInvalidosError, match="^El motivo no puede superar 255 caracteres$"):
        caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate("INACTIVO", "x" * 256))


def test_motivo_vacio_queda_en_null(caso) -> None:
    assert caso.ejecutar(18, CONDUCTOR, CambiarEstadoVehiculoCreate("INACTIVO", "   ")).data.motivo is None


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("repositorio, metodo", [
    ("vehiculos", "obtener_por_id"),
    ("vehiculos", "actualizar_estado"),
    ("vinculos", "listar_por_vehiculo"),
])
def test_falla_de_base_de_datos(vehiculos, vinculos, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"vehiculos": vehiculos, "vinculos": vinculos}[repositorio], metodo, caer)
    caso = ActualizarEstadoVehiculoUseCase(vehiculos, vinculos, ahora=lambda: AHORA)

    with pytest.raises(PersistenciaEstadoVehiculoError, match="^No fue posible actualizar el estado del vehículo$"):
        caso.ejecutar(18, CONDUCTOR, INACTIVAR)
