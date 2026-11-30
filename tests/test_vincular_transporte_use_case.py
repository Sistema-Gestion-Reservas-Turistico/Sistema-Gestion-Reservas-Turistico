from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.entities.ruta_transporte import RutaTransporte, Vehiculo
from app.domain.entities.vinculo_transporte import VinculoTransporte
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
from app.domain.interfaces.vinculo_transporte import DisponibilidadVehiculoService
from app.domain.models.vinculo_transporte import VincularTransporteCreate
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
DATOS = VincularTransporteCreate(id_ruta=44, id_vehiculo=18)


class DisponibilidadFija(DisponibilidadVehiculoService):
    """API_INT_DispoVehiculo simulada."""

    def __init__(self, disponible: bool = True, falla: Exception | None = None) -> None:
        self.disponible = disponible
        self.falla = falla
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
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Otro", fecha_inicio=date(2027, 2, 7), fecha_fin=date(2027, 2, 10)))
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
    repo.crear_si_no_existe(Vehiculo(18, "ABC123", capacidad=35, marca="Chevrolet", modelo_anio=2023, tipo_vehiculo="BUS"))
    repo.crear_si_no_existe(Vehiculo(19, "XYZ789", capacidad=30))
    repo.crear_si_no_existe(Vehiculo(20, "MIN001", capacidad=19))
    repo.crear_si_no_existe(Vehiculo(21, "OFF001", capacidad=40, estado="INACTIVO"))
    return repo


@pytest.fixture
def vinculos():
    return InMemoryVinculoTransporteRepository()


def caso_con(paquetes, rutas, vehiculos, vinculos, disponibilidad=None):
    return VincularTransportePaqueteUseCase(
        paquetes, rutas, vehiculos, vinculos,
        disponibilidad or DisponibilidadVehiculoInterna(vinculos, vehiculos),
    )


@pytest.fixture
def caso(paquetes, rutas, vehiculos, vinculos):
    return caso_con(paquetes, rutas, vehiculos, vinculos)


# ── Entidad: cruce de fechas ────────────────────────────────────────────


@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        (date(2027, 2, 5), date(2027, 2, 8), True),
        (date(2027, 2, 8), date(2027, 2, 10), True),   # comparten el día 8
        (date(2027, 2, 1), date(2027, 2, 5), True),    # comparten el día 5
        (date(2027, 2, 6), date(2027, 2, 7), True),    # contenido
        (date(2027, 2, 9), date(2027, 2, 12), False),
        (date(2027, 2, 1), date(2027, 2, 4), False),
    ],
)
def test_ocupa_vehiculo_entre(inicio, fin, esperado) -> None:
    vinculo = VinculoTransporte(1, 301, 44, 18, date(2027, 2, 5), date(2027, 2, 8))
    assert vinculo.ocupa_vehiculo_entre(inicio, fin) is esperado
    assert replace(vinculo, estado_vinculo="CANCELADO").ocupa_vehiculo_entre(inicio, fin) is False


# ── Vinculación exitosa ─────────────────────────────────────────────────


def test_vincula_ruta_y_vehiculo(caso, vinculos) -> None:
    respuesta = caso.ejecutar("301", DATOS)

    assert respuesta.mensaje == "Componente de transporte vinculado al paquete exitosamente"
    data = respuesta.data
    assert (data.id_paquete, data.id_ruta, data.id_vehiculo) == (301, 44, 18)
    assert (data.placa, data.capacidad) == ("ABC123", 35)
    assert (data.fecha_inicio, data.fecha_fin, data.estado_vinculo) == ("2027-02-05", "2027-02-08", "ASIGNADO")
    assert len(vinculos.listar_por_paquete(301)) == 1


def test_capacidad_igual_al_cupo_es_suficiente(caso) -> None:
    assert caso.ejecutar(301, replace(DATOS, id_vehiculo=19)).data.capacidad == 30


def test_un_paquete_admite_varios_vehiculos(caso, vinculos) -> None:
    caso.ejecutar(301, DATOS)
    caso.ejecutar(301, replace(DATOS, id_vehiculo=19))
    assert {v.id_vehiculo for v in vinculos.listar_por_paquete(301)} == {18, 19}


def test_consulta_disponibilidad_con_las_fechas_del_paquete(paquetes, rutas, vehiculos, vinculos) -> None:
    disponibilidad = DisponibilidadFija()
    caso_con(paquetes, rutas, vehiculos, vinculos, disponibilidad).ejecutar(301, DATOS)
    assert disponibilidad.consultas == [(18, date(2027, 2, 5), date(2027, 2, 8))]


# ── Disponibilidad (API_INT_DispoVehiculo) ──────────────────────────────


def test_vehiculo_reportado_ocupado(paquetes, rutas, vehiculos, vinculos) -> None:
    caso = caso_con(paquetes, rutas, vehiculos, vinculos, DisponibilidadFija(disponible=False))
    with pytest.raises(VehiculoNoDisponibleError, match="^El vehículo no está disponible para las fechas del paquete$"):
        caso.ejecutar(301, DATOS)
    assert vinculos.listar_por_paquete(301) == []


def test_vehiculo_ocupado_por_otro_paquete_que_se_cruza(caso) -> None:
    caso.ejecutar(301, DATOS)  # 5 al 8 de febrero
    with pytest.raises(VehiculoNoDisponibleError):
        caso.ejecutar(302, DATOS)  # 7 al 10 de febrero
    assert caso.ejecutar(303, DATOS).data.id_paquete == 303  # marzo: libre


def test_repositorio_rechaza_cruce_aunque_la_consulta_dijera_libre(paquetes, rutas, vehiculos, vinculos) -> None:
    # Dos solicitudes simultáneas: ambas vieron el vehículo libre.
    caso_con(paquetes, rutas, vehiculos, vinculos).ejecutar(301, DATOS)
    caso = caso_con(paquetes, rutas, vehiculos, vinculos, DisponibilidadFija(disponible=True))
    with pytest.raises(VehiculoNoDisponibleError):
        caso.ejecutar(302, DATOS)


@pytest.mark.parametrize("falla", [ConnectionError("Transporte caído"), TimeoutError()])
def test_transporte_no_responde(paquetes, rutas, vehiculos, vinculos, falla) -> None:
    caso = caso_con(paquetes, rutas, vehiculos, vinculos, DisponibilidadFija(falla=falla))
    with pytest.raises(PersistenciaVinculoError, match="^No fue posible vincular el transporte al paquete$"):
        caso.ejecutar(301, DATOS)


# ── Reglas del paquete y del vehículo ───────────────────────────────────


def test_paquete_publicado_no_admite_cambios(caso) -> None:
    with pytest.raises(PaqueteNoEditableError, match="no está en BORRADOR"):
        caso.ejecutar(304, DATOS)


def test_capacidad_menor_al_cupo(caso) -> None:
    with pytest.raises(CapacidadInsuficienteError, match=r"^La capacidad del vehículo \(19\) es menor que el cupo máximo del paquete \(30\)$"):
        caso.ejecutar(301, replace(DATOS, id_vehiculo=20))


def test_vehiculo_inactivo(caso) -> None:
    with pytest.raises(VehiculoInactivoError, match="^El vehículo no está ACTIVO$"):
        caso.ejecutar(301, replace(DATOS, id_vehiculo=21))


def test_mismo_vehiculo_dos_veces_en_el_paquete(caso) -> None:
    caso.ejecutar(301, DATOS)
    with pytest.raises(VinculoDuplicadoError, match="^El vehículo ya está vinculado a este paquete$"):
        caso.ejecutar(301, replace(DATOS, id_ruta=44))


@pytest.mark.parametrize(
    ("id_paquete", "datos", "error"),
    [
        (9999, DATOS, PaqueteNoEncontradoError),
        (301, replace(DATOS, id_ruta=9999), RutaNoEncontradaError),
        (301, replace(DATOS, id_vehiculo=9999), VehiculoNoEncontradoError),
    ],
)
def test_recursos_inexistentes(caso, id_paquete, datos, error) -> None:
    with pytest.raises(error):
        caso.ejecutar(id_paquete, datos)


# ── Datos de la solicitud ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("datos", "mensaje"),
    [
        (VincularTransporteCreate(id_ruta=44), "Debe indicar la ruta y el vehículo a vincular"),
        (VincularTransporteCreate(id_vehiculo=18), "Debe indicar la ruta y el vehículo a vincular"),
        (VincularTransporteCreate(), "Debe indicar la ruta y el vehículo a vincular"),
        (VincularTransporteCreate(id_ruta=0, id_vehiculo=18), "Los identificadores de la ruta y del vehículo deben ser enteros positivos"),
        (VincularTransporteCreate(id_ruta=44, id_vehiculo=-1), "Los identificadores de la ruta y del vehículo deben ser enteros positivos"),
    ],
)
def test_cuerpo_invalido(caso, datos, mensaje) -> None:
    with pytest.raises(DatosVinculoInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(301, datos)


@pytest.mark.parametrize("id_paquete", ["abc", "0", "-5", "3.1", "", True])
def test_identificador_de_paquete_invalido(caso, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError):
        caso.ejecutar(id_paquete, DATOS)


# ── Falla de base de datos ──────────────────────────────────────────────


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("paquetes", "obtener_por_id"), ("rutas", "obtener_por_id"), ("vehiculos", "obtener_por_id"), ("vinculos", "crear")],
)
def test_falla_de_base_de_datos(paquetes, rutas, vehiculos, vinculos, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    objetivo = {"paquetes": paquetes, "rutas": rutas, "vehiculos": vehiculos, "vinculos": vinculos}[repositorio]
    setattr(objetivo, metodo, caer)

    caso = caso_con(paquetes, rutas, vehiculos, vinculos, DisponibilidadFija())
    with pytest.raises(PersistenciaVinculoError):
        caso.ejecutar(301, DATOS)
