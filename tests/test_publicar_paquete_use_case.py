from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import AsignacionAlojamiento
from app.domain.entities.costeo_paquete import CosteoPaquete
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.vinculo_transporte import VinculoTransporte
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.exceptions.publicacion_paquete import (
    ComponentesFaltantesError,
    PaqueteYaPublicadoError,
    PersistenciaPublicacionError,
    TarifasFaltantesError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_tarifa_transporte_repository import (
    InMemoryTarifaTransporteRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.use_cases.cargar_tarifas_demostracion import CargarTarifasDemostracion
from app.services.use_cases.publicar_paquete import PublicarPaqueteUseCase


TASA = Decimal("0.19")
INICIO, FIN = date(2027, 2, 5), date(2027, 2, 8)
PAQUETE = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura en el Eje Cafetero",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=INICIO,
    fecha_fin=FIN,
    cupo_maximo=30,
    condiciones="",
)
HOTEL = Alojamiento(
    id_alojamiento=27,
    nombre="Hotel Aliado Central",
    direccion="Calle 21 # 15-30",
    id_municipio=63001,
    habitaciones=(HabitacionAlojamiento("DOBLE", 20, 2, 200000.0),),
)


class AlojamientosFijos(AlojamientoRepository):
    def __init__(self, *alojamientos: Alojamiento) -> None:
        self.datos = {a.id_alojamiento: a for a in alojamientos}

    def crear(self, alojamiento):
        raise NotImplementedError

    def actualizar(self, alojamiento):
        raise NotImplementedError

    def obtener_por_id(self, id_alojamiento):
        return self.datos.get(id_alojamiento)


@pytest.fixture
def repos():
    paquetes = InMemoryPaqueteTuristicoRepository()
    paquetes.crear_si_no_existe(PAQUETE)
    paquetes.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Sin componentes"))
    paquetes.crear_si_no_existe(replace(PAQUETE, id_paquete=304, nombre="Publicado", estado="PUBLICADO"))
    vinculos = InMemoryVinculoTransporteRepository()
    vinculos.crear(VinculoTransporte(0, 301, 44, 18, INICIO, FIN))
    asignaciones = InMemoryAsignacionAlojamientoRepository()
    asignaciones.crear(AsignacionAlojamiento(0, 301, 27, "DOBLE", 20, INICIO, FIN), 20)
    tarifas = InMemoryTarifaTransporteRepository()
    tarifas.definir_tarifa_dia(18, Decimal("1125000"))
    return {
        "paquetes": paquetes,
        "vinculos": vinculos,
        "asignaciones": asignaciones,
        "alojamientos": AlojamientosFijos(HOTEL),
        "tarifas": tarifas,
    }


def caso_con(repos, tasa=TASA) -> PublicarPaqueteUseCase:
    return PublicarPaqueteUseCase(
        repos["paquetes"], repos["vinculos"], repos["asignaciones"],
        repos["alojamientos"], repos["tarifas"], tasa,
    )


# ── Costeo (misma lógica que API_INT_CosteoTotal) ───────────────────────


def test_costeo_con_los_valores_del_ejemplo() -> None:
    costeo = CosteoPaquete(Decimal("4500000"), Decimal("12000000"), Decimal("3000000"), TASA)
    assert costeo.subtotal == Decimal("19500000")
    assert costeo.impuestos == Decimal("3705000")
    assert costeo.total == Decimal("23205000")


def test_costeo_redondea_impuestos_al_centavo() -> None:
    costeo = CosteoPaquete(Decimal("10.05"), Decimal("0"), Decimal("0"), TASA)
    assert costeo.impuestos == Decimal("1.91")  # 1.9095 -> 1.91
    assert costeo.total == Decimal("11.96")
    assert CosteoPaquete(Decimal("100"), Decimal("0"), Decimal("0"), Decimal("0")).total == Decimal("100")


# ── Publicación exitosa ─────────────────────────────────────────────────


def test_publica_con_el_desglose_de_costos(repos) -> None:
    respuesta = caso_con(repos).ejecutar("301")

    assert respuesta.mensaje == "Paquete publicado exitosamente"
    assert (respuesta.id_paquete, respuesta.estado) == (301, "PUBLICADO")
    costeo = respuesta.costeo
    # Transporte: 1.125.000 x 4 días. Alojamiento: 200.000 x 20 hab. x 3 noches.
    assert costeo.costo_transporte == Decimal("4500000")
    assert costeo.costo_alojamiento == Decimal("12000000")
    assert costeo.costo_alimentacion == Decimal("0")
    assert costeo.subtotal == Decimal("16500000")
    assert costeo.impuestos == Decimal("3135000")
    assert costeo.total == Decimal("19635000")

    publicado = repos["paquetes"].obtener_por_id(301)
    assert publicado.estado == "PUBLICADO"
    assert publicado.precio == Decimal("19635000")
    assert publicado.visible_para_clientes is True


def test_suma_varios_vehiculos_y_alojamientos(repos) -> None:
    repos["vinculos"].crear(VinculoTransporte(0, 301, 44, 19, INICIO, FIN))
    repos["tarifas"].definir_tarifa_dia(19, Decimal("500000"))
    repos["alojamientos"].datos[28] = replace(
        HOTEL, id_alojamiento=28, habitaciones=(HabitacionAlojamiento("SENCILLA", 5, 1, 100000.0),)
    )
    repos["asignaciones"].crear(AsignacionAlojamiento(0, 301, 28, "SENCILLA", 2, INICIO, date(2027, 2, 6)), 5)

    costeo = caso_con(repos).ejecutar(301).costeo
    assert costeo.costo_transporte == Decimal("6500000")   # 4.5M + 500.000 x 4
    assert costeo.costo_alojamiento == Decimal("12200000")  # 12M + 100.000 x 2 x 1


def test_cambio_de_tarifa_en_borrador_recalcula_el_total(repos) -> None:
    repos["tarifas"].definir_tarifa_dia(18, Decimal("1000000"))
    costeo = caso_con(repos).ejecutar(301).costeo
    assert costeo.costo_transporte == Decimal("4000000")
    assert costeo.total == Decimal("19040000")  # (4M + 12M) x 1,19


def test_tasa_de_impuestos_configurable(repos) -> None:
    costeo = caso_con(repos, Decimal("0")).ejecutar(301).costeo
    assert costeo.impuestos == Decimal("0") and costeo.total == costeo.subtotal


# ── Componentes y tarifas faltantes ─────────────────────────────────────


def test_sin_alojamiento(repos) -> None:
    repos["asignaciones"] = InMemoryAsignacionAlojamientoRepository()
    with pytest.raises(ComponentesFaltantesError, match="^El paquete no puede publicarse: faltan componentes obligatorios$") as error:
        caso_con(repos).ejecutar(301)
    assert error.value.faltantes == ["ALOJAMIENTO"]
    assert repos["paquetes"].obtener_por_id(301).estado == "BORRADOR"


def test_sin_ningun_componente(repos) -> None:
    with pytest.raises(ComponentesFaltantesError) as error:
        caso_con(repos).ejecutar(302)
    assert error.value.faltantes == ["TRANSPORTE", "ALOJAMIENTO"]


def test_vehiculo_sin_tarifa(repos) -> None:
    repos["tarifas"] = InMemoryTarifaTransporteRepository()
    with pytest.raises(TarifasFaltantesError, match="faltan tarifas de componentes") as error:
        caso_con(repos).ejecutar(301)
    assert error.value.componentes == ["TRANSPORTE"]
    assert repos["paquetes"].obtener_por_id(301).estado == "BORRADOR"


def test_alojamiento_sin_tarifa_del_tipo(repos) -> None:
    # El hotel se editó (NEW-02) y ya no tiene habitaciones DOBLE.
    repos["alojamientos"].datos[27] = replace(HOTEL, habitaciones=(HabitacionAlojamiento("TRIPLE", 5, 3, 1.0),))
    repos["tarifas"] = InMemoryTarifaTransporteRepository()
    with pytest.raises(TarifasFaltantesError) as error:
        caso_con(repos).ejecutar(301)
    assert error.value.componentes == ["TRANSPORTE", "ALOJAMIENTO"]


# ── Estado e identificador ──────────────────────────────────────────────


def test_paquete_ya_publicado(repos) -> None:
    with pytest.raises(PaqueteYaPublicadoError, match="^El paquete ya está publicado$"):
        caso_con(repos).ejecutar(304)


def test_no_se_publica_dos_veces(repos) -> None:
    caso_con(repos).ejecutar(301)
    with pytest.raises(PaqueteYaPublicadoError):
        caso_con(repos).ejecutar(301)


def test_publicacion_simultanea_la_detecta_el_repositorio(repos) -> None:
    repos["paquetes"].publicar(301, Decimal("1"))  # otra solicitud ganó
    with pytest.raises(PaqueteYaPublicadoError):
        repos["paquetes"].publicar(301, Decimal("2"))


def test_paquete_inexistente(repos) -> None:
    with pytest.raises(PaqueteNoEncontradoError):
        caso_con(repos).ejecutar(9999)


@pytest.mark.parametrize("id_paquete", ["abc", "0", "-1", "1.5"])
def test_identificador_invalido(repos, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError, match="^El identificador del paquete no es válido$"):
        caso_con(repos).ejecutar(id_paquete)


# ── Falla de base de datos ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [
        ("paquetes", "obtener_por_id"),
        ("paquetes", "publicar"),
        ("vinculos", "listar_por_paquete"),
        ("asignaciones", "listar_por_paquete"),
        ("alojamientos", "obtener_por_id"),
        ("tarifas", "obtener_tarifa_dia"),
    ],
)
def test_falla_de_base_de_datos(repos, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr(repos[repositorio], metodo, caer)

    with pytest.raises(PersistenciaPublicacionError, match="^No fue posible calcular los costos y publicar el paquete$"):
        caso_con(repos).ejecutar(301)
    if repositorio != "paquetes":
        assert repos["paquetes"].obtener_por_id(301).estado == "BORRADOR"


def test_tarifas_de_demostracion() -> None:
    tarifas = InMemoryTarifaTransporteRepository()
    tarifas.definir_tarifa_dia(2, Decimal("999"))
    CargarTarifasDemostracion(tarifas).ejecutar()
    assert tarifas.obtener_tarifa_dia(1) == Decimal("350000")
    assert tarifas.obtener_tarifa_dia(2) == Decimal("999")  # no sobrescribe
    assert tarifas.obtener_tarifa_dia(3) is None
