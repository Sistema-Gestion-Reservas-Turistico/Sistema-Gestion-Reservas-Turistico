import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.departamento import Departamento
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.entities.pais import Pais
from app.domain.exceptions.alojamiento import IdentificadorAlojamientoInvalidoError
from app.domain.exceptions.asignacion_alojamiento import AlojamientoActivoNoEncontradoError
from app.domain.exceptions.ficha_alojamiento import PersistenciaFichaAlojamientoError
from app.repositories.adapters.in_memory_alojamiento_repository import InMemoryAlojamientoRepository
from app.repositories.adapters.in_memory_territorio_repository import InMemoryTerritorioRepository
from app.services.use_cases.consultar_ficha_alojamiento import ConsultarFichaAlojamientoUseCase


def territorios_quindio() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_pais_si_no_existe(Pais(57, "Colombia"))
    repo.crear_departamento_si_no_existe(Departamento(63, 57, "Quindío"))
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63))
    repo.crear_municipio_si_no_existe(MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False))
    return repo


HOTEL = Alojamiento(
    27, "Hotel Aliado Central", "Calle 20 # 14-35", 63001,
    (
        HabitacionAlojamiento("SENCILLA", 10, 1, 120000.0),
        HabitacionAlojamiento("DOBLE", 30, 2, 180000.0),
    ),
    descripcion="Hotel en el centro de Armenia con acceso a rutas de café.",
    servicios=("WIFI", "PISCINA", "DESAYUNO"),
    imagenes=("https://cdn.example.com/hoteles/27/principal.jpg", "https://cdn.example.com/hoteles/27/lobby.jpg"),
)


@pytest.fixture
def caso() -> ConsultarFichaAlojamientoUseCase:
    alojamientos = InMemoryAlojamientoRepository()
    alojamientos.crear_si_no_existe(HOTEL)
    alojamientos.crear_si_no_existe(Alojamiento(28, "Inactivo", "Calle 1", 63001, (), estado="INACTIVO"))
    alojamientos.crear_si_no_existe(Alojamiento(29, "En Calarcá", "Calle 2", 63130, ()))
    alojamientos.crear_si_no_existe(Alojamiento(30, "Sin municipio", "Calle 3", 99999, ()))
    return ConsultarFichaAlojamientoUseCase(alojamientos, territorios_quindio())


def test_arma_la_ficha_completa(caso) -> None:
    respuesta = caso.ejecutar(27)
    data = respuesta.data
    assert respuesta.mensaje == "Consulta de ficha del alojamiento exitosa"
    assert (data.id_alojamiento, data.nombre, data.direccion) == (27, "Hotel Aliado Central", "Calle 20 # 14-35")
    assert data.descripcion == "Hotel en el centro de Armenia con acceso a rutas de café."
    assert (data.municipio, data.departamento) == ("Armenia", "Quindío")
    assert data.servicios == ["WIFI", "PISCINA", "DESAYUNO"]
    assert data.imagenes == list(HOTEL.imagenes)
    assert data.total_habitaciones == 40


def test_acepta_el_id_como_texto(caso) -> None:
    assert caso.ejecutar(" 27 ").data.id_alojamiento == 27


def test_sin_servicios_ni_imagenes_devuelve_listas_vacias() -> None:
    alojamientos = InMemoryAlojamientoRepository()
    alojamientos.crear_si_no_existe(Alojamiento(5, "Simple", "Calle 9", 63001, ()))
    data = ConsultarFichaAlojamientoUseCase(alojamientos, territorios_quindio()).ejecutar(5).data
    assert (data.servicios, data.imagenes, data.total_habitaciones, data.descripcion) == ([], [], 0, "")


# ── Filtro de alojamientos activos ──────────────────────────────────────


@pytest.mark.parametrize("id_alojamiento", [9999, 28, 29, 30])
def test_inexistente_inactivo_o_de_municipio_deshabilitado(caso, id_alojamiento) -> None:
    with pytest.raises(AlojamientoActivoNoEncontradoError, match="No existe un alojamiento activo con el identificador indicado"):
        caso.ejecutar(id_alojamiento)


@pytest.mark.parametrize("id_alojamiento", ["abc", "0", "-5", "2.5", ""])
def test_id_invalido(caso, id_alojamiento) -> None:
    with pytest.raises(IdentificadorAlojamientoInvalidoError, match="El identificador del alojamiento no es válido"):
        caso.ejecutar(id_alojamiento)


def test_falla_de_base_de_datos() -> None:
    class Caido(InMemoryAlojamientoRepository):
        def obtener_por_id(self, id_alojamiento):
            raise ConnectionError("BD no disponible")

    with pytest.raises(PersistenciaFichaAlojamientoError, match="No fue posible consultar la ficha del alojamiento"):
        ConsultarFichaAlojamientoUseCase(Caido(), territorios_quindio()).ejecutar(27)
