from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.ruta_transporte import Vehiculo
from app.domain.exceptions.vehiculo import (
    DatosVehiculoInvalidosError,
    PersistenciaVehiculoError,
    PlacaDuplicadaError,
)
from app.domain.models.vehiculo import RegistrarVehiculoCreate
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryVehiculoRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_transporte import (
    CargarParametrosTransporte,
)
from app.services.use_cases.listar_parametros_transporte import TIPO_VEHICULO
from app.services.use_cases.registrar_vehiculo import RegistrarVehiculoUseCase


DATOS_VALIDOS = RegistrarVehiculoCreate(
    placa="ABC123",
    marca="Chevrolet",
    modelo_anio=2023,
    capacidad=35,
    tipo_vehiculo="BUS",
)
ANIO_MAXIMO = date.today().year + 1


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosTransporte(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def vehiculos() -> InMemoryVehiculoRepository:
    return InMemoryVehiculoRepository()


@pytest.fixture
def caso(vehiculos, valores) -> RegistrarVehiculoUseCase:
    return RegistrarVehiculoUseCase(vehiculos, valores)


def test_registra_vehiculo_en_estado_activo(caso, vehiculos) -> None:
    respuesta = caso.ejecutar(DATOS_VALIDOS)

    assert respuesta.mensaje == "Vehículo registrado exitosamente"
    assert respuesta.success is True
    data = respuesta.data
    assert (data.placa, data.marca, data.modelo_anio, data.capacidad) == (
        "ABC123", "Chevrolet", 2023, 35,
    )
    assert (data.tipo_vehiculo, data.estado) == ("BUS", "ACTIVO")
    guardado = vehiculos.obtener_por_id(data.id_vehiculo)
    assert guardado.estado == "ACTIVO"
    assert guardado.id_conductor is None  # aún sin asignar (HU-25)


def test_normaliza_placa_tipo_y_marca(caso) -> None:
    data = caso.ejecutar(
        replace(DATOS_VALIDOS, placa=" abc123 ", tipo_vehiculo="bus", marca="  Chevrolet ")
    ).data
    assert (data.placa, data.tipo_vehiculo, data.marca) == ("ABC123", "BUS", "Chevrolet")


# ── Formato de la placa ─────────────────────────────────────────────────


@pytest.mark.parametrize("placa", ["AB123", "ABCD123", "ABC12", "ABC1234", "123ABC", "ABC-123", "AB1234", "ÁBC123", "ABC 123"])
def test_placa_con_formato_invalido(caso, placa) -> None:
    with pytest.raises(DatosVehiculoInvalidosError, match="formato AAA123"):
        caso.ejecutar(replace(DATOS_VALIDOS, placa=placa))


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"placa": None}, "La placa es obligatoria"),
        ({"placa": "  "}, "La placa es obligatoria"),
        ({"marca": None}, "La marca es obligatoria"),
        ({"marca": ""}, "La marca es obligatoria"),
        ({"marca": "x" * 51}, "La marca no puede superar 50 caracteres"),
        ({"modelo_anio": None}, "El año del modelo es obligatorio"),
        ({"modelo_anio": 1899}, f"El año del modelo debe ser un entero entre 1900 y {ANIO_MAXIMO}"),
        ({"modelo_anio": ANIO_MAXIMO + 1}, f"El año del modelo debe ser un entero entre 1900 y {ANIO_MAXIMO}"),
        ({"capacidad": 0}, "La capacidad debe ser un número entero mayor a 0"),
        ({"capacidad": -3}, "La capacidad debe ser un número entero mayor a 0"),
        ({"capacidad": None}, "La capacidad debe ser un número entero mayor a 0"),
        ({"capacidad": True}, "La capacidad debe ser un número entero mayor a 0"),
        ({"tipo_vehiculo": None}, "El tipo de vehículo es obligatorio"),
        ({"tipo_vehiculo": " "}, "El tipo de vehículo es obligatorio"),
        ({"tipo_vehiculo": "AVION"}, "El tipo de vehículo indicado no es un valor activo de la categoría TIPO_VEHICULO"),
    ],
)
def test_datos_invalidos(caso, cambios, mensaje) -> None:
    with pytest.raises(DatosVehiculoInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(replace(DATOS_VALIDOS, **cambios))


def test_limites_validos_de_anio_y_capacidad(caso) -> None:
    caso.ejecutar(replace(DATOS_VALIDOS, placa="AAA111", modelo_anio=1900, capacidad=1))
    caso.ejecutar(replace(DATOS_VALIDOS, placa="AAA222", modelo_anio=ANIO_MAXIMO))


def test_tipo_de_vehiculo_inactivo_es_rechazado(caso, valores) -> None:
    bus = next(v for v in valores.listar(TIPO_VEHICULO) if v.codigo == "BUS")
    valores.actualizar_estado(TIPO_VEHICULO, bus.id, False)

    with pytest.raises(DatosVehiculoInvalidosError, match="TIPO_VEHICULO"):
        caso.ejecutar(DATOS_VALIDOS)


# ── Unicidad de la placa ────────────────────────────────────────────────


def test_placa_repetida_es_rechazada(caso) -> None:
    caso.ejecutar(DATOS_VALIDOS)
    with pytest.raises(PlacaDuplicadaError, match="^La placa ya está registrada$"):
        caso.ejecutar(replace(DATOS_VALIDOS, placa="abc123", marca="Otra"))


def test_ids_continuan_despues_de_los_vehiculos_existentes(caso, vehiculos) -> None:
    vehiculos.crear_si_no_existe(Vehiculo(1, "TUR123"))
    vehiculos.crear_si_no_existe(Vehiculo(2, "TUR456"))

    assert caso.ejecutar(DATOS_VALIDOS).data.id_vehiculo == 3
    with pytest.raises(PlacaDuplicadaError):
        caso.ejecutar(replace(DATOS_VALIDOS, placa="TUR123"))


# ── Falla de base de datos ──────────────────────────────────────────────


def test_falla_al_guardar_es_error_de_persistencia(vehiculos, valores) -> None:
    def caer(_):
        raise ConnectionError("BD no disponible")

    vehiculos.registrar = caer
    caso = RegistrarVehiculoUseCase(vehiculos, valores)
    with pytest.raises(PersistenciaVehiculoError, match="^No fue posible registrar el vehículo$"):
        caso.ejecutar(DATOS_VALIDOS)


def test_falla_al_consultar_parametros_es_error_de_persistencia(vehiculos, valores) -> None:
    def caer(_):
        raise ConnectionError("BD no disponible")

    valores.listar_activos = caer
    caso = RegistrarVehiculoUseCase(vehiculos, valores)
    with pytest.raises(PersistenciaVehiculoError):
        caso.ejecutar(DATOS_VALIDOS)


def test_tipo_vehiculo_bus_esta_en_los_parametros(valores) -> None:
    codigos = [v.codigo for v in valores.listar(TIPO_VEHICULO)]
    assert codigos == ["AUTOMOVIL", "CAMIONETA", "MINIBUS", "AUTOBUS", "BUS"]
