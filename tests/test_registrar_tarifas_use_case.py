from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.entities.alimentacion import PlanAlimentacion
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.tarifas_paquete import TarifasPaquete
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.exceptions.publicacion_paquete import TarifasFaltantesError
from app.domain.exceptions.tarifas_paquete import (
    DatosTarifasInvalidosError,
    PaquetePublicadoTarifasError,
    PersistenciaTarifasError,
)
from app.domain.models.tarifas_paquete import RegistrarTarifasCreate
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_tarifas_paquete_repository import (
    InMemoryPlanAlimentacionRepository,
    InMemoryTarifasPaqueteRepository,
)
from app.repositories.adapters.in_memory_tarifa_transporte_repository import (
    InMemoryTarifaTransporteRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.use_cases.publicar_paquete import PublicarPaqueteUseCase
from app.services.use_cases.registrar_tarifas_paquete import RegistrarTarifasPaqueteUseCase


INICIO, FIN = date(2027, 2, 5), date(2027, 2, 8)
PAQUETE = PaqueteTuristico(
    id_paquete=301, nombre="Aventura", descripcion="", id_destino=15, categoria="AVENTURA",
    nivel_exigencia="MEDIO", fecha_inicio=INICIO, fecha_fin=FIN, cupo_maximo=30, condiciones="",
)
COMPLETAS = RegistrarTarifasCreate(4500000, 12000000, 3000000, "COP")


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    repo = InMemoryPaqueteTuristicoRepository()
    repo.crear_si_no_existe(PAQUETE)                                                     # todo vinculado + plan
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Publicado", estado="PUBLICADO"))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=304, nombre="Sin plan"))          # sin plan de alimentación
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=305, nombre="Sin transporte"))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=306, nombre="Sin alojamiento"))
    return repo


@pytest.fixture
def vinculos() -> InMemoryVinculoTransporteRepository:
    repo = InMemoryVinculoTransporteRepository()
    for id_paquete, id_vehiculo in ((301, 18), (304, 19), (306, 20)):
        repo.crear(VinculoTransporte(0, id_paquete, 44, id_vehiculo, INICIO, FIN))
    return repo


@pytest.fixture
def asignaciones() -> InMemoryAsignacionAlojamientoRepository:
    repo = InMemoryAsignacionAlojamientoRepository()
    for id_paquete in (301, 304, 305):
        repo.crear(AsignacionAlojamiento(0, id_paquete, 27, "DOBLE", 2, INICIO, FIN), 100)
    return repo


@pytest.fixture
def planes() -> InMemoryPlanAlimentacionRepository:
    repo = InMemoryPlanAlimentacionRepository()
    repo.guardar(PlanAlimentacion(301, 12, "DESAYUNO", 4))
    return repo


@pytest.fixture
def tarifas() -> InMemoryTarifasPaqueteRepository:
    return InMemoryTarifasPaqueteRepository()


@pytest.fixture
def caso(paquetes, vinculos, asignaciones, planes, tarifas) -> RegistrarTarifasPaqueteUseCase:
    return RegistrarTarifasPaqueteUseCase(paquetes, vinculos, asignaciones, planes, tarifas)


# ── Registro y subtotal parcial ─────────────────────────────────────────


def test_registra_tarifas_completas(caso, tarifas) -> None:
    respuesta = caso.ejecutar("301", COMPLETAS)

    assert respuesta.mensaje == "Tarifas del paquete registradas exitosamente"
    d = respuesta.data
    assert (d.id_paquete, d.costo_transporte, d.costo_alojamiento, d.costo_alimentacion) == (301, 4500000, 12000000, 3000000)
    assert (d.moneda, d.subtotal_parcial, d.estado_tarifas) == ("COP", 19500000, "COMPLETAS")
    assert tarifas.obtener(301) == TarifasPaquete(301, Decimal("4500000"), Decimal("12000000"), Decimal("3000000"))


def test_subtotal_con_centavos(caso) -> None:
    d = caso.ejecutar(301, RegistrarTarifasCreate(100.5, 200.25, 0, "cop")).data
    assert (d.subtotal_parcial, d.moneda) == (300.75, "COP")


def test_costos_en_cero_son_validos(caso) -> None:
    assert caso.ejecutar(301, RegistrarTarifasCreate(0, 0, 0, "COP")).data.subtotal_parcial == 0


def test_registrar_de_nuevo_reemplaza(caso, tarifas) -> None:
    caso.ejecutar(301, COMPLETAS)
    caso.ejecutar(301, replace(COMPLETAS, costo_transporte=5000000))
    assert tarifas.obtener(301).costo_transporte == Decimal("5000000")


# ── Obligatoriedad según los componentes vinculados ─────────────────────


def test_sin_plan_la_alimentacion_queda_en_cero(caso) -> None:
    d = caso.ejecutar(304, replace(COMPLETAS, costo_alimentacion=None)).data
    assert (d.costo_alimentacion, d.subtotal_parcial) == (0, 16500000)


def test_sin_plan_acepta_alimentacion_en_cero(caso) -> None:
    assert caso.ejecutar(304, replace(COMPLETAS, costo_alimentacion=0)).success is True


@pytest.mark.parametrize(
    ("id_paquete", "datos", "mensaje"),
    [
        (301, replace(COMPLETAS, costo_alimentacion=None), "El paquete tiene plan de alimentación; costo_alimentacion es obligatorio"),
        (304, COMPLETAS, "El paquete no tiene plan de alimentación; no se puede registrar costo_alimentacion"),
        (305, COMPLETAS, "El paquete no tiene transporte vinculado; no se puede registrar costo_transporte"),
        (306, COMPLETAS, "El paquete no tiene alojamiento asignado; no se puede registrar costo_alojamiento"),
    ],
)
def test_costos_de_componentes_no_vinculados(caso, id_paquete, datos, mensaje) -> None:
    with pytest.raises(DatosTarifasInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(id_paquete, datos)


# ── Datos inválidos ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (replace(COMPLETAS, costo_transporte=-100), "Los costos deben ser números mayores o iguales a 0"),
        (replace(COMPLETAS, costo_alimentacion=-1), "Los costos deben ser números mayores o iguales a 0"),
        (replace(COMPLETAS, costo_alojamiento=float("inf")), "Los costos deben ser números mayores o iguales a 0"),
        (replace(COMPLETAS, costo_transporte=True), "Los costos deben ser números mayores o iguales a 0"),
        (replace(COMPLETAS, costo_transporte=None), "Los costos de transporte y alojamiento son obligatorios"),
        (replace(COMPLETAS, costo_alojamiento=None), "Los costos de transporte y alojamiento son obligatorios"),
        (replace(COMPLETAS, moneda="USD"), "La moneda debe ser COP"),
        (replace(COMPLETAS, moneda=None), "La moneda debe ser COP"),
    ],
)
def test_datos_invalidos(caso, datos, mensaje) -> None:
    with pytest.raises(DatosTarifasInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(301, datos)


def test_el_costo_invalido_se_reporta_aunque_el_paquete_este_publicado(caso) -> None:
    with pytest.raises(DatosTarifasInvalidosError):
        caso.ejecutar(302, replace(COMPLETAS, costo_transporte=-100))


# ── Estado del paquete ──────────────────────────────────────────────────


def test_paquete_publicado(caso) -> None:
    with pytest.raises(
        PaquetePublicadoTarifasError,
        match="^El paquete ya está publicado; no se pueden modificar sus tarifas$",
    ):
        caso.ejecutar(302, COMPLETAS)


def test_paquete_inexistente(caso) -> None:
    with pytest.raises(PaqueteNoEncontradoError):
        caso.ejecutar(9999, COMPLETAS)


@pytest.mark.parametrize("id_paquete", ["abc", "0"])
def test_identificador_invalido(caso, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError):
        caso.ejecutar(id_paquete, COMPLETAS)


# ── 503 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("paquetes", "obtener_por_id"), ("vinculos", "listar_por_paquete"), ("planes", "tiene_plan"), ("tarifas", "guardar")],
)
def test_falla_de_base_de_datos(paquetes, vinculos, asignaciones, planes, tarifas, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    objetivo = {"paquetes": paquetes, "vinculos": vinculos, "planes": planes, "tarifas": tarifas}[repositorio]
    setattr(objetivo, metodo, caer)

    with pytest.raises(PersistenciaTarifasError, match="^No fue posible registrar las tarifas del paquete$"):
        RegistrarTarifasPaqueteUseCase(paquetes, vinculos, asignaciones, planes, tarifas).ejecutar(301, COMPLETAS)


# ── HU-50 consolida con estas tarifas ───────────────────────────────────


@pytest.fixture
def publicar(paquetes, vinculos, asignaciones, tarifas):
    alojamientos = InMemoryAlojamientoRepository()
    alojamientos.crear_si_no_existe(Alojamiento(27, "Hotel", "Calle 1", 63001, (HabitacionAlojamiento("DOBLE", 50, 2, 100000.0),)))
    return PublicarPaqueteUseCase(
        paquetes, vinculos, asignaciones, alojamientos,
        InMemoryTarifaTransporteRepository(), Decimal("0.19"), tarifas,
    )


def test_hu50_usa_las_tarifas_de_new07(caso, publicar) -> None:
    caso.ejecutar(301, COMPLETAS)
    costeo = publicar.ejecutar(301).costeo

    assert (costeo.costo_transporte, costeo.costo_alojamiento, costeo.costo_alimentacion) == (
        Decimal("4500000.00"), Decimal("12000000.00"), Decimal("3000000.00"),
    )
    assert (costeo.subtotal, costeo.total) == (Decimal("19500000.00"), Decimal("23205000.00"))


def test_hu50_recalcula_con_las_tarifas_reemplazadas(caso, publicar) -> None:
    caso.ejecutar(301, COMPLETAS)
    caso.ejecutar(301, replace(COMPLETAS, costo_transporte=5500000))
    assert publicar.ejecutar(301).costeo.subtotal == Decimal("20500000.00")


def test_hu50_sin_tarifas_new07_usa_las_de_referencia(publicar) -> None:
    # Sin tarifa diaria del vehículo 19 (paquete 304) faltan tarifas de transporte.
    with pytest.raises(TarifasFaltantesError):
        publicar.ejecutar(304)
