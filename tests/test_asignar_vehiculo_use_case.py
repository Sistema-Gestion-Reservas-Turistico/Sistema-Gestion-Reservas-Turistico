import re
from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.ruta_transporte import RutaTransporte, Vehiculo
from app.domain.exceptions.mapa_ruta import RutaNoEncontradaError
from app.domain.exceptions.vinculo_transporte import (
    CapacidadInsuficienteError,
    DatosAsignacionInvalidosError,
    PaqueteNoEditableError,
    PaqueteNoEncontradoError,
    PersistenciaVinculoError,
    VehiculoInactivoError,
    VehiculoNoDisponibleError,
    VehiculoNoEncontradoError,
    VinculoDuplicadoError,
)
from app.domain.interfaces.vinculo_transporte import DisponibilidadVehiculoService
from app.domain.models.vinculo_transporte import (
    AsignarVehiculoCreate,
    VincularTransporteCreate,
)
from app.repositories.adapters.disponibilidad_vehiculo_interna import (
    DisponibilidadVehiculoInterna,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_vinculo_transporte_repository import (
    InMemoryVinculoTransporteRepository,
)
from app.services.use_cases.asignar_vehiculo_paquete_ruta import (
    AsignarVehiculoPaqueteRutaUseCase,
)
from app.services.use_cases.vincular_transporte_paquete import (
    VincularTransportePaqueteUseCase,
)


PAQUETE = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura en el Eje Cafetero",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 2, 5),
    fecha_fin=date(2027, 2, 8),
    cupo_maximo=30,
    condiciones="",
)
DATOS = AsignarVehiculoCreate(id_vehiculo=18, id_paquete=301, id_ruta=44)


class DisponibilidadFija(DisponibilidadVehiculoService):
    """API_INT_DispoVehiculo simulada."""

    def __init__(self, disponible: bool = True, falla: Exception | None = None) -> None:
        self.disponible, self.falla = disponible, falla
        self.consultas = []

    def esta_disponible(self, id_vehiculo, fecha_inicio, fecha_fin):
        self.consultas.append((id_vehiculo, fecha_inicio, fecha_fin))
        if self.falla:
            raise self.falla
        return self.disponible


@pytest.fixture
def paquetes():
    repo = InMemoryPaqueteTuristicoRepository()
    repo.crear_si_no_existe(PAQUETE)
    # Se cruza con el 301 (7 y 8 de febrero).
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Cruce", fecha_inicio=date(2027, 2, 7), fecha_fin=date(2027, 2, 10)))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=303, nombre="Marzo", fecha_inicio=date(2027, 3, 1), fecha_fin=date(2027, 3, 3)))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=304, nombre="Publicado", estado="PUBLICADO"))
    return repo


@pytest.fixture
def rutas():
    repo = InMemoryRutaTransporteRepository()
    repo.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento", id_destino=15))
    return repo


@pytest.fixture
def vehiculos():
    repo = InMemoryVehiculoRepository()
    repo.crear_si_no_existe(Vehiculo(18, "ABC123", capacidad=35))
    repo.crear_si_no_existe(Vehiculo(19, "JUSTO1", capacidad=30))
    repo.crear_si_no_existe(Vehiculo(20, "MIN001", capacidad=29))
    repo.crear_si_no_existe(Vehiculo(21, "OFF001", capacidad=40, estado="INACTIVO"))
    return repo


@pytest.fixture
def vinculos():
    return InMemoryVinculoTransporteRepository()


@pytest.fixture
def caso(paquetes, rutas, vehiculos, vinculos):
    return AsignarVehiculoPaqueteRutaUseCase(
        paquetes, rutas, vehiculos, vinculos, DisponibilidadVehiculoInterna(vinculos, vehiculos)
    )


def exacto(mensaje: str) -> str:
    return f"^{re.escape(mensaje)}$"


# ── Asignación exitosa ──────────────────────────────────────────────────


def test_asignacion_exitosa(caso, vinculos) -> None:
    respuesta = caso.ejecutar(DATOS)

    assert respuesta.success is True
    assert respuesta.mensaje == "Vehículo asignado al paquete y a la ruta exitosamente"
    data = respuesta.data
    assert (data.id_asignacion, data.id_vehiculo, data.placa) == (1, 18, "ABC123")
    assert (data.id_paquete, data.id_ruta) == (301, 44)
    assert (data.fecha_inicio, data.fecha_fin, data.estado) == ("2027-02-05", "2027-02-08", "ASIGNADO")
    assert len(vinculos.listar_por_paquete(301)) == 1


def test_consulta_api_int_dispo_vehiculo_con_las_fechas_del_paquete(paquetes, rutas, vehiculos, vinculos) -> None:
    dispo = DisponibilidadFija()
    AsignarVehiculoPaqueteRutaUseCase(paquetes, rutas, vehiculos, vinculos, dispo).ejecutar(DATOS)
    assert dispo.consultas == [(18, date(2027, 2, 5), date(2027, 2, 8))]


# ── Capacidad frente al cupo ────────────────────────────────────────────


def test_capacidad_igual_al_cupo_es_suficiente(caso) -> None:
    assert caso.ejecutar(replace(DATOS, id_vehiculo=19)).data.placa == "JUSTO1"


def test_capacidad_menor_al_cupo_se_rechaza(caso) -> None:
    with pytest.raises(
        CapacidadInsuficienteError,
        match=exacto("La capacidad del vehículo (29) es menor que el cupo máximo del paquete (30)"),
    ):
        caso.ejecutar(replace(DATOS, id_vehiculo=20))


def test_vehiculo_inactivo(caso) -> None:
    with pytest.raises(VehiculoInactivoError, match=exacto("El vehículo no está ACTIVO")):
        caso.ejecutar(replace(DATOS, id_vehiculo=21))


# ── Estado BORRADOR, duplicado y disponibilidad ─────────────────────────


def test_solo_se_asigna_a_paquetes_en_borrador(caso) -> None:
    with pytest.raises(PaqueteNoEditableError):
        caso.ejecutar(replace(DATOS, id_paquete=304))


def test_no_se_asigna_dos_veces_el_mismo_vehiculo_al_paquete(caso) -> None:
    caso.ejecutar(DATOS)
    with pytest.raises(VinculoDuplicadoError, match=exacto("El vehículo ya está vinculado a este paquete")):
        caso.ejecutar(DATOS)


def test_otro_vehiculo_al_mismo_paquete_si_se_permite(caso) -> None:
    caso.ejecutar(DATOS)
    assert caso.ejecutar(replace(DATOS, id_vehiculo=19)).data.id_asignacion == 2


def test_vehiculo_ocupado_en_fechas_que_se_cruzan(caso) -> None:
    caso.ejecutar(DATOS)
    with pytest.raises(
        VehiculoNoDisponibleError, match=exacto("El vehículo no está disponible para las fechas del paquete")
    ):
        caso.ejecutar(replace(DATOS, id_paquete=302))


def test_mismo_vehiculo_en_fechas_que_no_se_cruzan(caso) -> None:
    caso.ejecutar(DATOS)
    assert caso.ejecutar(replace(DATOS, id_paquete=303)).success is True


def test_api_int_dispo_vehiculo_reporta_ocupado(paquetes, rutas, vehiculos, vinculos) -> None:
    caso = AsignarVehiculoPaqueteRutaUseCase(
        paquetes, rutas, vehiculos, vinculos, DisponibilidadFija(disponible=False)
    )
    with pytest.raises(VehiculoNoDisponibleError):
        caso.ejecutar(DATOS)
    assert vinculos.listar_por_paquete(301) == []


# ── Regla compartida con HU-47 ──────────────────────────────────────────


def test_comparte_las_asignaciones_con_hu47(paquetes, rutas, vehiculos, vinculos) -> None:
    dispo = DisponibilidadVehiculoInterna(vinculos, vehiculos)
    hu47 = VincularTransportePaqueteUseCase(paquetes, rutas, vehiculos, vinculos, dispo)
    hu25 = AsignarVehiculoPaqueteRutaUseCase(paquetes, rutas, vehiculos, vinculos, dispo)

    hu47.ejecutar(301, VincularTransporteCreate(id_ruta=44, id_vehiculo=18))
    with pytest.raises(VinculoDuplicadoError):
        hu25.ejecutar(DATOS)
    with pytest.raises(VehiculoNoDisponibleError):
        hu25.ejecutar(replace(DATOS, id_paquete=302))

    hu25.ejecutar(replace(DATOS, id_vehiculo=19))
    with pytest.raises(VinculoDuplicadoError):
        hu47.ejecutar(301, VincularTransporteCreate(id_ruta=44, id_vehiculo=19))


# ── 404 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("cambios", "error"),
    [
        ({"id_paquete": 999}, PaqueteNoEncontradoError),
        ({"id_ruta": 999}, RutaNoEncontradaError),
        ({"id_vehiculo": 999}, VehiculoNoEncontradoError),
    ],
)
def test_paquete_ruta_o_vehiculo_inexistente(caso, cambios, error) -> None:
    with pytest.raises(error):
        caso.ejecutar(replace(DATOS, **cambios))


# ── 400 ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "datos",
    [
        AsignarVehiculoCreate(id_vehiculo=18, id_paquete=301),
        AsignarVehiculoCreate(id_paquete=301, id_ruta=44),
        AsignarVehiculoCreate(id_vehiculo=18, id_ruta=44),
        AsignarVehiculoCreate(),
    ],
)
def test_cuerpo_incompleto(caso, datos) -> None:
    with pytest.raises(DatosAsignacionInvalidosError, match=exacto("Debe indicar el vehículo, el paquete y la ruta")):
        caso.ejecutar(datos)


@pytest.mark.parametrize("valor", [0, -4, True])
def test_identificadores_no_positivos(caso, valor) -> None:
    with pytest.raises(DatosAsignacionInvalidosError, match="deben ser enteros positivos"):
        caso.ejecutar(replace(DATOS, id_ruta=valor))


# ── 503 ─────────────────────────────────────────────────────────────────


def test_falla_de_base_de_datos(caso, vinculos) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    vinculos.crear = caer

    with pytest.raises(PersistenciaVinculoError, match=exacto("No fue posible asignar el vehículo al paquete")):
        caso.ejecutar(DATOS)


def test_falla_al_leer_el_paquete(caso, paquetes) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    paquetes.obtener_por_id = caer

    with pytest.raises(PersistenciaVinculoError, match=exacto("No fue posible asignar el vehículo al paquete")):
        caso.ejecutar(DATOS)


def test_api_int_dispo_vehiculo_no_responde(paquetes, rutas, vehiculos, vinculos) -> None:
    caso = AsignarVehiculoPaqueteRutaUseCase(
        paquetes, rutas, vehiculos, vinculos, DisponibilidadFija(falla=TimeoutError())
    )
    with pytest.raises(PersistenciaVinculoError, match=exacto("No fue posible asignar el vehículo al paquete")):
        caso.ejecutar(DATOS)


def test_hu47_conserva_su_mensaje_de_503(paquetes, rutas, vehiculos, vinculos) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    vinculos.crear = caer
    hu47 = VincularTransportePaqueteUseCase(
        paquetes, rutas, vehiculos, vinculos, DisponibilidadFija()
    )
    with pytest.raises(PersistenciaVinculoError, match=exacto("No fue posible vincular el transporte al paquete")):
        hu47.ejecutar(301, VincularTransporteCreate(id_ruta=44, id_vehiculo=18))
