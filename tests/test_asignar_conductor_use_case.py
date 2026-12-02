from dataclasses import replace
from datetime import date, datetime

import pytest

from app.domain.entities.asignacion_conductor import AsignacionConductor
from app.domain.entities.ruta_transporte import Vehiculo
from app.domain.entities.usuario import Usuario
from app.domain.exceptions.asignacion_conductor import (
    ConductorNoDisponibleError,
    ConductorNoEncontradoError,
    DatosAsignacionConductorInvalidosError,
    PersistenciaAsignacionConductorError,
    VehiculoConOtroConductorError,
    VehiculoNoActivoError,
)
from app.domain.exceptions.vinculo_transporte import VehiculoNoEncontradoError
from app.domain.models.asignacion_conductor import AsignarConductorCreate
from app.repositories.adapters.in_memory_asignacion_conductor_repository import (
    InMemoryAsignacionConductorRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_usuario_repository import (
    InMemoryUsuarioRepository,
)
from app.services.use_cases.asignar_conductor_vehiculo import AsignarConductorVehiculoUseCase


AHORA = datetime(2026, 12, 1, 8, 0)


def usuario(nombres, apellidos, correo, rol="Conductor", estado="ACTIVO") -> Usuario:
    return Usuario(
        id=0, tipo_documento="CC", numero_documento=correo, nombres=nombres,
        apellidos=apellidos, correo=correo, telefono=None, password_hash="x",
        rol=rol, estado=estado, acepta_tratamiento_datos=True,
        fecha_aceptacion_datos=AHORA, intentos_fallidos=0, bloqueado_hasta=None,
        creado_en=AHORA,
    )


@pytest.fixture
def usuarios() -> InMemoryUsuarioRepository:
    repo = InMemoryUsuarioRepository()
    repo.registrar(usuario("Carlos", "Rojas", "carlos@correo.com"))              # id 1
    repo.registrar(usuario("Ana", "Pérez", "ana@correo.com"))                    # id 2
    repo.registrar(usuario("Cliente", "Normal", "cli@correo.com", rol="Cliente"))  # id 3
    repo.registrar(usuario("Inactivo", "Conductor", "ina@correo.com", estado="BLOQUEADO"))  # id 4
    return repo


@pytest.fixture
def vehiculos() -> InMemoryVehiculoRepository:
    repo = InMemoryVehiculoRepository()
    repo.crear_si_no_existe(Vehiculo(18, "ABC123", capacidad=35))
    repo.crear_si_no_existe(Vehiculo(20, "XYZ789", capacidad=30))
    repo.crear_si_no_existe(Vehiculo(21, "OFF001", capacidad=40, estado="INACTIVO"))
    return repo


@pytest.fixture
def asignaciones() -> InMemoryAsignacionConductorRepository:
    return InMemoryAsignacionConductorRepository()


@pytest.fixture
def caso(vehiculos, usuarios, asignaciones) -> AsignarConductorVehiculoUseCase:
    return AsignarConductorVehiculoUseCase(vehiculos, usuarios, asignaciones)


def datos(id_conductor=1, inicio="2027-02-05", fin="2027-02-08") -> AsignarConductorCreate:
    return AsignarConductorCreate(id_conductor=id_conductor, fecha_inicio=inicio, fecha_fin=fin)


# ── Asignación exitosa ──────────────────────────────────────────────────


def test_asigna_el_conductor(caso, asignaciones) -> None:
    respuesta = caso.ejecutar("18", datos())

    assert respuesta.success is True
    assert respuesta.mensaje == "Conductor asignado al vehículo exitosamente"
    d = respuesta.data
    assert (d.id_vehiculo, d.placa, d.id_conductor, d.nombre_conductor) == (18, "ABC123", 1, "Carlos Rojas")
    assert (d.fecha_inicio, d.fecha_fin, d.estado_asignacion) == ("2027-02-05", "2027-02-08", "ASIGNADO")
    assert len(asignaciones.listar_por_conductor(1)) == 1


def test_un_solo_dia_es_valido(caso) -> None:
    assert caso.ejecutar(18, datos(inicio="2027-02-05", fin="2027-02-05")).success is True


# ── Cruce de horarios ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("inicio", "fin"),
    [
        ("2027-02-06", "2027-02-07"),  # dentro
        ("2027-02-01", "2027-02-05"),  # termina el día que empieza la otra
        ("2027-02-08", "2027-02-12"),  # empieza el día que termina la otra
        ("2027-02-01", "2027-02-20"),  # la contiene
    ],
)
def test_conductor_con_cruce_de_horario(caso, inicio, fin) -> None:
    caso.ejecutar(18, datos())
    with pytest.raises(
        ConductorNoDisponibleError,
        match="^Error de disponibilidad: el conductor ya tiene una asignación en esa fecha y hora$",
    ):
        caso.ejecutar(20, datos(inicio=inicio, fin=fin))


def test_sin_cruce_si_las_fechas_no_se_tocan(caso) -> None:
    caso.ejecutar(18, datos())
    assert caso.ejecutar(20, datos(inicio="2027-02-09", fin="2027-02-10")).success is True


def test_el_mismo_conductor_en_otro_rango_del_mismo_vehiculo(caso) -> None:
    caso.ejecutar(18, datos())
    assert caso.ejecutar(18, datos(inicio="2027-03-01", fin="2027-03-03")).success is True


# ── Reemplazo de conductor ──────────────────────────────────────────────


def test_nuevo_conductor_en_el_mismo_vehiculo_y_rango_reemplaza(caso, asignaciones) -> None:
    primera = caso.ejecutar(18, datos(id_conductor=1))
    segunda = caso.ejecutar(18, datos(id_conductor=2))

    assert segunda.data.nombre_conductor == "Ana Pérez"
    assert [a.id_conductor for a in asignaciones.listar_por_vehiculo(18)] == [2]
    assert asignaciones.listar_por_conductor(1) == []  # Carlos queda libre
    assert primera.data.fecha_inicio == segunda.data.fecha_inicio


def test_el_reemplazado_queda_libre_para_otro_vehiculo(caso) -> None:
    caso.ejecutar(18, datos(id_conductor=1))
    caso.ejecutar(18, datos(id_conductor=2))
    assert caso.ejecutar(20, datos(id_conductor=1)).success is True


def test_repetir_la_misma_asignacion_es_idempotente(caso, asignaciones) -> None:
    caso.ejecutar(18, datos())
    caso.ejecutar(18, datos())
    assert len(asignaciones.listar_por_vehiculo(18)) == 1


def test_otro_conductor_en_parte_del_rango_del_vehiculo(caso) -> None:
    caso.ejecutar(18, datos(id_conductor=1))
    with pytest.raises(VehiculoConOtroConductorError):
        caso.ejecutar(18, datos(id_conductor=2, inicio="2027-02-07", fin="2027-02-10"))


def test_el_reemplazo_tampoco_puede_cruzarse_con_otra_asignacion_del_nuevo(caso) -> None:
    caso.ejecutar(18, datos(id_conductor=1))
    caso.ejecutar(20, datos(id_conductor=2, inicio="2027-02-06", fin="2027-02-06"))
    with pytest.raises(ConductorNoDisponibleError):
        caso.ejecutar(18, datos(id_conductor=2))


# ── Vehículo y conductor ────────────────────────────────────────────────


def test_vehiculo_inexistente(caso) -> None:
    with pytest.raises(VehiculoNoEncontradoError):
        caso.ejecutar(9999, datos())


def test_vehiculo_inactivo(caso) -> None:
    with pytest.raises(VehiculoNoActivoError, match="^El vehículo no está ACTIVO$"):
        caso.ejecutar(21, datos())


@pytest.mark.parametrize("id_conductor", [999, 3, 4])  # inexistente, rol Cliente, bloqueado
def test_conductor_inexistente_inactivo_o_sin_rol(caso, id_conductor) -> None:
    with pytest.raises(
        ConductorNoEncontradoError,
        match="^No existe un conductor activo con el identificador indicado$",
    ):
        caso.ejecutar(18, datos(id_conductor=id_conductor))


# ── Datos inválidos ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("entrada", "mensaje"),
    [
        (AsignarConductorCreate(fecha_inicio="2027-02-05", fecha_fin="2027-02-08"), "Debe indicar el conductor a asignar"),
        (datos(id_conductor=0), "El identificador del conductor debe ser un entero positivo"),
        (datos(id_conductor=True), "El identificador del conductor debe ser un entero positivo"),
        (datos(inicio=None), "Debe indicar la fecha de inicio y la fecha de fin"),
        (datos(fin="  "), "Debe indicar la fecha de inicio y la fecha de fin"),
        (datos(inicio="05/02/2027"), "La fecha de inicio debe tener el formato YYYY-MM-DD"),
        (datos(fin="2027-02-30"), "La fecha de fin debe tener el formato YYYY-MM-DD"),
        (datos(inicio="2027-02-08", fin="2027-02-05"), "La fecha de fin no puede ser anterior a la fecha de inicio"),
    ],
)
def test_datos_invalidos(caso, entrada, mensaje) -> None:
    with pytest.raises(DatosAsignacionConductorInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(18, entrada)


@pytest.mark.parametrize("id_vehiculo", ["abc", "0", "-1", True])
def test_identificador_de_vehiculo_invalido(caso, id_vehiculo) -> None:
    with pytest.raises(DatosAsignacionConductorInvalidosError, match="^El identificador del vehículo no es válido$"):
        caso.ejecutar(id_vehiculo, datos())


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("vehiculos", "obtener_por_id"), ("usuarios", "buscar_por_id"), ("asignaciones", "registrar")],
)
def test_falla_de_base_de_datos(vehiculos, usuarios, asignaciones, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"vehiculos": vehiculos, "usuarios": usuarios, "asignaciones": asignaciones}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaAsignacionConductorError, match="^No fue posible asignar el conductor al vehículo$"):
        AsignarConductorVehiculoUseCase(vehiculos, usuarios, asignaciones).ejecutar(18, datos())


# ── Entidad ─────────────────────────────────────────────────────────────


def test_cruce_de_fechas_incluye_los_extremos() -> None:
    a = AsignacionConductor(1, 18, 1, date(2027, 2, 5), date(2027, 2, 8))
    assert a.se_cruza_con(date(2027, 2, 8), date(2027, 2, 9))
    assert not a.se_cruza_con(date(2027, 2, 9), date(2027, 2, 10))
    assert a.mismo_vehiculo_y_rango(replace(a, id_conductor=2))
    assert not a.mismo_vehiculo_y_rango(replace(a, id_vehiculo=20))
