import re
from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.asignacion_alojamiento import (
    AsignacionAlojamiento,
    calcular_noches,
    habitaciones_ocupadas,
)
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.exceptions.asignacion_alojamiento import (
    AlojamientoActivoNoEncontradoError,
    DatosAsignacionInvalidosError,
    HabitacionesNoDisponiblesError,
    PaqueteNoEditableAlojamientoError,
    PersistenciaAsignacionError,
    TipoHabitacionNoOfrecidoError,
)
from app.domain.exceptions.paquete_turistico import (
    IdentificadorPaqueteInvalidoError,
    PaqueteNoEncontradoError,
)
from app.domain.interfaces.alojamiento import AlojamientoRepository
from app.domain.interfaces.asignacion_alojamiento import DisponibilidadHotelService
from app.domain.models.asignacion_alojamiento import AsignarAlojamientoCreate
from app.domain.models.parametros_alojamiento_alimentacion import TIPO_HABITACION
from app.repositories.adapters.disponibilidad_hotel_interna import (
    DisponibilidadHotelInterna,
)
from app.repositories.adapters.in_memory_asignacion_alojamiento_repository import (
    InMemoryAsignacionAlojamientoRepository,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.asignar_alojamiento_paquete import (
    AsignarAlojamientoPaqueteUseCase,
)
from app.services.use_cases.cargar_parametros_alojamiento_alimentacion import (
    CargarParametrosAlojamientoAlimentacion,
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
HOTEL = Alojamiento(
    id_alojamiento=27,
    nombre="Hotel Aliado Central",
    direccion="Calle 21 # 15-30",
    id_municipio=63001,
    habitaciones=(
        HabitacionAlojamiento("SENCILLA", 10, 1, 120000),
        HabitacionAlojamiento("DOBLE", 20, 2, 180000),
        HabitacionAlojamiento("TRIPLE", 10, 3, 240000),
    ),
)
DATOS = AsignarAlojamientoCreate(
    id_alojamiento=27,
    tipo_habitacion="DOBLE",
    cantidad_habitaciones=15,
    fecha_ingreso="2027-02-05",
    fecha_salida="2027-02-08",
)


class AlojamientosFijos(AlojamientoRepository):
    def __init__(self, *alojamientos: Alojamiento) -> None:
        self._datos = {a.id_alojamiento: a for a in alojamientos}

    def crear(self, alojamiento):
        raise NotImplementedError

    def actualizar(self, alojamiento):
        raise NotImplementedError

    def obtener_por_id(self, id_alojamiento):
        return self._datos.get(id_alojamiento)


class DisponibilidadFija(DisponibilidadHotelService):
    """API_INT_DispoHotel simulada."""

    def __init__(self, libres: int = 100, falla: Exception | None = None) -> None:
        self.libres, self.falla = libres, falla
        self.consultas = []

    def habitaciones_libres(self, id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida):
        self.consultas.append((id_alojamiento, tipo_habitacion, fecha_ingreso, fecha_salida))
        if self.falla:
            raise self.falla
        return self.libres


@pytest.fixture
def paquetes():
    repo = InMemoryPaqueteTuristicoRepository()
    repo.crear_si_no_existe(PAQUETE)
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Mismas fechas"))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=304, nombre="Publicado", estado="PUBLICADO"))
    return repo


@pytest.fixture
def alojamientos():
    return AlojamientosFijos(HOTEL, replace(HOTEL, id_alojamiento=28, nombre="Cerrado", estado="INACTIVO"))


@pytest.fixture
def asignaciones():
    return InMemoryAsignacionAlojamientoRepository()


@pytest.fixture
def valores():
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosAlojamientoAlimentacion(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


def caso_con(paquetes, alojamientos, asignaciones, valores, disponibilidad=None):
    return AsignarAlojamientoPaqueteUseCase(
        paquetes, alojamientos, asignaciones, valores,
        disponibilidad or DisponibilidadHotelInterna(alojamientos, asignaciones),
    )


@pytest.fixture
def caso(paquetes, alojamientos, asignaciones, valores):
    return caso_con(paquetes, alojamientos, asignaciones, valores)


# ── Entidad: noches y ocupación ─────────────────────────────────────────


def test_calculo_de_noches() -> None:
    assert calcular_noches(date(2027, 2, 5), date(2027, 2, 8)) == 3
    assert calcular_noches(date(2027, 2, 28), date(2027, 3, 1)) == 1


def test_habitaciones_ocupadas_se_cuentan_por_noche() -> None:
    def asignacion(cantidad, ingreso, salida, tipo="DOBLE"):
        return AsignacionAlojamiento(0, 1, 27, tipo, cantidad, ingreso, salida)

    reservas = [
        asignacion(5, date(2027, 2, 5), date(2027, 2, 6)),   # noche del 5
        asignacion(7, date(2027, 2, 7), date(2027, 2, 8)),   # noche del 7
        asignacion(9, date(2027, 2, 1), date(2027, 2, 5)),   # sale el 5: no ocupa
        asignacion(30, date(2027, 2, 5), date(2027, 2, 8), "TRIPLE"),
    ]
    # Las dos DOBLE no se cruzan entre sí: el máximo en una noche es 7, no 12.
    assert habitaciones_ocupadas(reservas, "DOBLE", date(2027, 2, 5), date(2027, 2, 8)) == 7
    assert habitaciones_ocupadas(reservas, "DOBLE", date(2027, 2, 8), date(2027, 2, 9)) == 0


# ── Asignación exitosa ──────────────────────────────────────────────────


def test_asigna_alojamiento(caso, asignaciones) -> None:
    respuesta = caso.ejecutar("301", DATOS)

    assert respuesta.mensaje == "Alojamiento asignado al paquete exitosamente"
    data = respuesta.data
    assert (data.id_paquete, data.id_alojamiento, data.nombre_alojamiento) == (301, 27, "Hotel Aliado Central")
    assert (data.tipo_habitacion, data.cantidad_habitaciones) == ("DOBLE", 15)
    assert (data.fecha_ingreso, data.fecha_salida, data.noches) == ("2027-02-05", "2027-02-08", 3)
    assert data.estado_asignacion == "ASIGNADO"
    assert len(asignaciones.listar_por_paquete(301)) == 1


def test_estadia_parcial_dentro_del_paquete(caso) -> None:
    datos = replace(DATOS, fecha_ingreso="2027-02-06", fecha_salida="2027-02-07", tipo_habitacion="doble")
    data = caso.ejecutar(301, datos).data
    assert (data.noches, data.tipo_habitacion) == (1, "DOBLE")


def test_consulta_disponibilidad_con_tipo_y_fechas(paquetes, alojamientos, asignaciones, valores) -> None:
    disponibilidad = DisponibilidadFija()
    caso_con(paquetes, alojamientos, asignaciones, valores, disponibilidad).ejecutar(301, DATOS)
    assert disponibilidad.consultas == [(27, "DOBLE", date(2027, 2, 5), date(2027, 2, 8))]


# ── Disponibilidad (API_INT_DispoHotel) ─────────────────────────────────


MENSAJE_SIN_HABITACIONES = (
    "El alojamiento no tiene habitaciones disponibles del tipo y cantidad "
    "solicitados para las fechas indicadas"
)


def test_solo_8_habitaciones_libres(paquetes, alojamientos, asignaciones, valores) -> None:
    caso = caso_con(paquetes, alojamientos, asignaciones, valores, DisponibilidadFija(libres=8))
    with pytest.raises(HabitacionesNoDisponiblesError, match=f"^{MENSAJE_SIN_HABITACIONES}$"):
        caso.ejecutar(301, DATOS)
    assert asignaciones.listar_por_paquete(301) == []


def test_habitaciones_tomadas_por_otro_paquete(caso) -> None:
    caso.ejecutar(302, replace(DATOS, cantidad_habitaciones=12))  # quedan 8 de 20
    with pytest.raises(HabitacionesNoDisponiblesError):
        caso.ejecutar(301, DATOS)
    assert caso.ejecutar(301, replace(DATOS, cantidad_habitaciones=8)).data.cantidad_habitaciones == 8


def test_repositorio_rechaza_sobreventa_aunque_la_consulta_dijera_libre(paquetes, alojamientos, asignaciones, valores) -> None:
    caso_con(paquetes, alojamientos, asignaciones, valores).ejecutar(302, replace(DATOS, cantidad_habitaciones=12))
    caso = caso_con(paquetes, alojamientos, asignaciones, valores, DisponibilidadFija(libres=100))
    with pytest.raises(HabitacionesNoDisponiblesError):
        caso.ejecutar(301, DATOS)


@pytest.mark.parametrize("falla", [ConnectionError("Alojamiento caído"), TimeoutError()])
def test_alojamiento_no_responde(paquetes, alojamientos, asignaciones, valores, falla) -> None:
    caso = caso_con(paquetes, alojamientos, asignaciones, valores, DisponibilidadFija(falla=falla))
    with pytest.raises(PersistenciaAsignacionError, match="^No fue posible asignar el alojamiento al paquete$"):
        caso.ejecutar(301, DATOS)


# ── Fechas ──────────────────────────────────────────────────────────────


FUERA_DEL_PAQUETE = "Las fechas de alojamiento deben estar dentro de las fechas del paquete"


@pytest.mark.parametrize(
    ("ingreso", "salida", "mensaje"),
    [
        ("2027-02-04", "2027-02-10", FUERA_DEL_PAQUETE),
        ("2027-02-04", "2027-02-06", FUERA_DEL_PAQUETE),
        ("2027-02-06", "2027-02-09", FUERA_DEL_PAQUETE),
        ("2027-02-08", "2027-02-08", "La fecha de salida debe ser posterior a la fecha de ingreso"),
        ("2027-02-07", "2027-02-06", "La fecha de salida debe ser posterior a la fecha de ingreso"),
        ("05/02/2027", "2027-02-08", "La fecha de ingreso debe tener el formato YYYY-MM-DD"),
        ("2027-02-05", "2027-02-30", "La fecha de salida debe tener el formato YYYY-MM-DD"),
    ],
)
def test_fechas_invalidas(caso, ingreso, salida, mensaje) -> None:
    with pytest.raises(DatosAsignacionInvalidosError, match=f"^{re.escape(mensaje)}$"):
        caso.ejecutar(301, replace(DATOS, fecha_ingreso=ingreso, fecha_salida=salida))


# ── Reglas del paquete, el tipo y el alojamiento ────────────────────────


def test_paquete_publicado_no_admite_cambios(caso) -> None:
    with pytest.raises(PaqueteNoEditableAlojamientoError, match="no está en BORRADOR"):
        caso.ejecutar(304, DATOS)


def test_tipo_de_habitacion_inexistente_o_inactivo(caso, valores) -> None:
    with pytest.raises(DatosAsignacionInvalidosError, match="^El tipo de habitación SUITE no es un valor activo de la categoría TIPO_HABITACION$"):
        caso.ejecutar(301, replace(DATOS, tipo_habitacion="SUITE"))

    doble = next(v for v in valores.listar(TIPO_HABITACION) if v.codigo == "DOBLE")
    valores.actualizar_estado(TIPO_HABITACION, doble.id, False)
    with pytest.raises(DatosAsignacionInvalidosError, match="DOBLE no es un valor activo"):
        caso.ejecutar(301, DATOS)


def test_alojamiento_que_no_ofrece_el_tipo(caso) -> None:
    with pytest.raises(TipoHabitacionNoOfrecidoError, match="^El alojamiento no ofrece habitaciones del tipo FAMILIAR$"):
        caso.ejecutar(301, replace(DATOS, tipo_habitacion="FAMILIAR"))


@pytest.mark.parametrize("id_alojamiento", [9999, 28])
def test_alojamiento_inexistente_o_inactivo(caso, id_alojamiento) -> None:
    with pytest.raises(AlojamientoActivoNoEncontradoError, match="^No existe un alojamiento activo con el identificador indicado$"):
        caso.ejecutar(301, replace(DATOS, id_alojamiento=id_alojamiento))


def test_paquete_inexistente(caso) -> None:
    with pytest.raises(PaqueteNoEncontradoError):
        caso.ejecutar(9999, DATOS)


# ── Datos de la solicitud ───────────────────────────────────────────────


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_alojamiento": None}, "Debe indicar el alojamiento, el tipo de habitación, la cantidad de habitaciones y las fechas de ingreso y salida"),
        ({"tipo_habitacion": " "}, "Debe indicar el alojamiento, el tipo de habitación, la cantidad de habitaciones y las fechas de ingreso y salida"),
        ({"cantidad_habitaciones": None}, "Debe indicar el alojamiento, el tipo de habitación, la cantidad de habitaciones y las fechas de ingreso y salida"),
        ({"fecha_salida": None}, "Debe indicar el alojamiento, el tipo de habitación, la cantidad de habitaciones y las fechas de ingreso y salida"),
        ({"id_alojamiento": 0}, "El identificador del alojamiento debe ser un entero positivo"),
        ({"cantidad_habitaciones": 0}, "La cantidad de habitaciones debe ser un entero mayor a 0"),
        ({"cantidad_habitaciones": True}, "La cantidad de habitaciones debe ser un entero mayor a 0"),
    ],
)
def test_cuerpo_invalido(caso, cambios, mensaje) -> None:
    with pytest.raises(DatosAsignacionInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(301, replace(DATOS, **cambios))


@pytest.mark.parametrize("id_paquete", ["abc", "0", "-1", ""])
def test_identificador_de_paquete_invalido(caso, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError):
        caso.ejecutar(id_paquete, DATOS)


# ── Falla de base de datos ──────────────────────────────────────────────


@pytest.mark.parametrize("objetivo", ["paquetes", "alojamientos", "valores", "asignaciones"])
def test_falla_de_base_de_datos(paquetes, alojamientos, asignaciones, valores, objetivo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    repo, metodo = {
        "paquetes": (paquetes, "obtener_por_id"),
        "alojamientos": (alojamientos, "obtener_por_id"),
        "valores": (valores, "listar_activos"),
        "asignaciones": (asignaciones, "crear"),
    }[objetivo]
    setattr(repo, metodo, caer)

    caso = caso_con(paquetes, alojamientos, asignaciones, valores, DisponibilidadFija())
    with pytest.raises(PersistenciaAsignacionError):
        caso.ejecutar(301, DATOS)
