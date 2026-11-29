from dataclasses import replace

import pytest

from app.domain.entities.alojamiento import Alojamiento, HabitacionAlojamiento
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.exceptions.alojamiento import (
    AlojamientoDuplicadoError,
    AlojamientoNoEncontradoError,
    DatosAlojamientoInvalidosError,
    IdentificadorAlojamientoInvalidoError,
    MunicipioHabilitadoNoEncontradoError,
    PersistenciaAlojamientoError,
)
from app.domain.models.alojamiento import AlojamientoCreate, HabitacionCreate
from app.domain.models.parametros_alojamiento_alimentacion import TIPO_HABITACION
from app.repositories.adapters.in_memory_alojamiento_repository import (
    InMemoryAlojamientoRepository,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_alojamiento_alimentacion import (
    CargarParametrosAlojamientoAlimentacion,
)
from app.services.use_cases.gestionar_alojamiento import (
    ActualizarAlojamientoUseCase,
    RegistrarAlojamientoUseCase,
)


HABITACIONES = [
    HabitacionCreate("SENCILLA", 10, 1, 120000),
    HabitacionCreate("DOBLE", 20, 2, 180000.5),
    HabitacionCreate("TRIPLE", 10, 3, 240000),
]
DATOS_VALIDOS = AlojamientoCreate(
    nombre="Hotel Aliado Central",
    descripcion="Hotel en el centro",
    direccion="Calle 21 # 15-30",
    id_municipio=63001,
    latitud=4.5339,
    longitud=-75.6811,
    servicios=["wifi", "PISCINA", "WIFI"],
    habitaciones=HABITACIONES,
    imagenes=["https://almacenamiento.ejemplo.com/a.jpg"],
)


def territorios_de_prueba() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63)
    )
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False)
    )
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63)
    )
    return repo


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosAlojamientoAlimentacion(
        InMemoryCategoriaParametroRepository(), repo
    ).ejecutar()
    return repo


@pytest.fixture
def alojamientos() -> InMemoryAlojamientoRepository:
    return InMemoryAlojamientoRepository()


@pytest.fixture
def registrar(alojamientos, valores) -> RegistrarAlojamientoUseCase:
    return RegistrarAlojamientoUseCase(alojamientos, territorios_de_prueba(), valores)


@pytest.fixture
def actualizar(alojamientos, valores) -> ActualizarAlojamientoUseCase:
    return ActualizarAlojamientoUseCase(alojamientos, territorios_de_prueba(), valores)


# ── Entidad ─────────────────────────────────────────────────────────────


def test_total_y_tipos_de_habitacion() -> None:
    alojamiento = Alojamiento(
        id_alojamiento=1,
        nombre="Hotel",
        direccion="Calle 1",
        id_municipio=63001,
        habitaciones=(
            HabitacionAlojamiento("DOBLE", 20, 2, 1.0),
            HabitacionAlojamiento("SENCILLA", 10, 1, 1.0),
            HabitacionAlojamiento("TRIPLE", 10, 3, 1.0),
        ),
    )
    assert alojamiento.total_habitaciones == 40
    assert alojamiento.tipos_habitacion == ["DOBLE", "SENCILLA", "TRIPLE"]
    assert alojamiento.visible_en_catalogo is True
    assert replace(alojamiento, estado="INACTIVO").visible_en_catalogo is False


def test_mismo_nombre_y_municipio_ignora_mayusculas_y_espacios() -> None:
    base = Alojamiento(1, "Hotel Aliado Central", "Calle 1", 63001, ())
    assert replace(base, id_alojamiento=2, nombre="  hotel   ALIADO central ").tiene_mismo_nombre_y_municipio(base)
    assert not replace(base, id_municipio=63690).tiene_mismo_nombre_y_municipio(base)


# ── Registro ────────────────────────────────────────────────────────────


def test_registra_alojamiento_activo(registrar, alojamientos) -> None:
    respuesta = registrar.ejecutar(DATOS_VALIDOS)

    assert respuesta.mensaje == "Alojamiento registrado exitosamente"
    data = respuesta.data
    assert (data.id_alojamiento, data.nombre, data.id_municipio) == (1, "Hotel Aliado Central", 63001)
    assert data.total_habitaciones == 40
    assert data.tipos_habitacion == ["SENCILLA", "DOBLE", "TRIPLE"]
    assert data.estado == "ACTIVO"

    guardado = alojamientos.obtener_por_id(1)
    assert guardado.servicios == ("WIFI", "PISCINA")
    assert guardado.imagenes == ("https://almacenamiento.ejemplo.com/a.jpg",)
    assert guardado.habitaciones[1].precio_noche == 180000.5
    assert (guardado.latitud, guardado.longitud) == (4.5339, -75.6811)


def test_campos_opcionales_pueden_omitirse(registrar, alojamientos) -> None:
    datos = AlojamientoCreate(
        nombre="Hostal", direccion="Calle 2", id_municipio=63001,
        habitaciones=[HabitacionCreate("sencilla", 3, 1, 50000)],
    )
    respuesta = registrar.ejecutar(datos)
    assert respuesta.data.tipos_habitacion == ["SENCILLA"]  # código normalizado
    guardado = alojamientos.obtener_por_id(respuesta.data.id_alojamiento)
    assert (guardado.descripcion, guardado.servicios, guardado.imagenes) == ("", (), ())
    assert guardado.latitud is None


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"nombre": None}, "El nombre del alojamiento es obligatorio"),
        ({"nombre": "  "}, "El nombre del alojamiento es obligatorio"),
        ({"direccion": ""}, "La dirección es obligatoria"),
        ({"id_municipio": None}, "El identificador del municipio es obligatorio"),
        ({"id_municipio": 0}, "El identificador del municipio debe ser un entero positivo"),
        ({"habitaciones": []}, "El alojamiento debe tener al menos un tipo de habitación con cantidad mayor a 0"),
        ({"habitaciones": None}, "El alojamiento debe tener al menos un tipo de habitación con cantidad mayor a 0"),
        ({"habitaciones": [HabitacionCreate(None, 1, 1, 1)]}, "Cada habitación debe indicar el tipo de habitación"),
        ({"habitaciones": [HabitacionCreate("SENCILLA", 0, 1, 1)]}, "La cantidad de habitaciones debe ser un entero mayor a 0"),
        ({"habitaciones": [HabitacionCreate("SENCILLA", None, 1, 1)]}, "La cantidad de habitaciones debe ser un entero mayor a 0"),
        ({"habitaciones": [HabitacionCreate("SENCILLA", 2, 0, 1)]}, "La capacidad de personas debe ser un entero mayor a 0"),
        ({"habitaciones": [HabitacionCreate("SENCILLA", 2, 1, 0)]}, "El precio por noche debe ser un número mayor a 0"),
        ({"habitaciones": [HabitacionCreate("SENCILLA", 2, 1, None)]}, "El precio por noche debe ser un número mayor a 0"),
        ({"habitaciones": [HabitacionCreate("SENCILLA", 2, 1, float("inf"))]}, "El precio por noche debe ser un número mayor a 0"),
        (
            {"habitaciones": [HabitacionCreate("SENCILLA", 2, 1, 1), HabitacionCreate("sencilla", 1, 1, 1)]},
            "El tipo de habitación SENCILLA está repetido",
        ),
        ({"habitaciones": [HabitacionCreate("SUITE", 2, 1, 1)]}, "El tipo de habitación SUITE no es un valor activo de la categoría TIPO_HABITACION"),
        ({"latitud": None}, "La latitud y la longitud deben enviarse juntas"),
        ({"latitud": 91.0}, "La latitud debe estar entre -90 y 90"),
        ({"longitud": -181.0}, "La longitud debe estar entre -180 y 180"),
        ({"servicios": ["WIFI", " "]}, "Cada servicio debe ser un código de texto no vacío"),
        ({"imagenes": ["ftp://servidor/a.jpg"]}, "Cada imagen debe ser una URL http o https válida"),
        ({"imagenes": ["fachada.jpg"]}, "Cada imagen debe ser una URL http o https válida"),
    ],
)
def test_datos_invalidos(registrar, cambios, mensaje) -> None:
    with pytest.raises(DatosAlojamientoInvalidosError, match=f"^{mensaje}$"):
        registrar.ejecutar(replace(DATOS_VALIDOS, **cambios))


def test_tipo_de_habitacion_inactivo_es_rechazado(registrar, valores) -> None:
    doble = next(v for v in valores.listar(TIPO_HABITACION) if v.codigo == "DOBLE")
    valores.actualizar_estado(TIPO_HABITACION, doble.id, False)
    with pytest.raises(DatosAlojamientoInvalidosError, match="DOBLE no es un valor activo"):
        registrar.ejecutar(DATOS_VALIDOS)


@pytest.mark.parametrize("id_municipio", [9999, 63130])
def test_municipio_inexistente_o_deshabilitado(registrar, id_municipio) -> None:
    with pytest.raises(MunicipioHabilitadoNoEncontradoError):
        registrar.ejecutar(replace(DATOS_VALIDOS, id_municipio=id_municipio))


def test_mismo_nombre_en_el_mismo_municipio_es_duplicado(registrar) -> None:
    registrar.ejecutar(DATOS_VALIDOS)
    with pytest.raises(AlojamientoDuplicadoError, match="^Ya existe un alojamiento con el mismo nombre en el municipio$"):
        registrar.ejecutar(replace(DATOS_VALIDOS, nombre="hotel aliado  central"))
    # El mismo nombre en otro municipio sí se permite.
    assert registrar.ejecutar(replace(DATOS_VALIDOS, id_municipio=63690)).data.id_alojamiento == 2


@pytest.mark.parametrize("metodo", ["crear", "obtener_municipio", "listar_activos"])
def test_falla_de_base_de_datos_al_registrar(alojamientos, valores, metodo) -> None:
    territorios = territorios_de_prueba()
    def caer(*_):
        raise ConnectionError("BD no disponible")
    objetivo = {"crear": alojamientos, "obtener_municipio": territorios, "listar_activos": valores}[metodo]
    setattr(objetivo, metodo, caer)

    caso = RegistrarAlojamientoUseCase(alojamientos, territorios, valores)
    with pytest.raises(PersistenciaAlojamientoError, match="^No fue posible registrar el alojamiento$"):
        caso.ejecutar(DATOS_VALIDOS)


# ── Edición ─────────────────────────────────────────────────────────────


def test_edita_conservando_id_y_estado(registrar, actualizar, alojamientos) -> None:
    id_alojamiento = registrar.ejecutar(DATOS_VALIDOS).data.id_alojamiento
    alojamientos._alojamientos[id_alojamiento] = replace(
        alojamientos.obtener_por_id(id_alojamiento), estado="INACTIVO"
    )

    respuesta = actualizar.ejecutar(
        str(id_alojamiento),
        replace(DATOS_VALIDOS, nombre="Hotel Aliado Plaza", habitaciones=[HabitacionCreate("DOBLE", 5, 2, 1)]),
    )

    assert respuesta.mensaje == "Alojamiento actualizado exitosamente"
    assert respuesta.data.id_alojamiento == id_alojamiento
    assert respuesta.data.nombre == "Hotel Aliado Plaza"
    assert (respuesta.data.total_habitaciones, respuesta.data.tipos_habitacion) == (5, ["DOBLE"])
    assert respuesta.data.estado == "INACTIVO"


def test_editar_con_su_propio_nombre_no_es_duplicado(registrar, actualizar) -> None:
    id_alojamiento = registrar.ejecutar(DATOS_VALIDOS).data.id_alojamiento
    assert actualizar.ejecutar(id_alojamiento, DATOS_VALIDOS).data.id_alojamiento == id_alojamiento


def test_editar_con_nombre_de_otro_alojamiento_es_duplicado(registrar, actualizar) -> None:
    registrar.ejecutar(DATOS_VALIDOS)
    segundo = registrar.ejecutar(replace(DATOS_VALIDOS, nombre="Hotel Dos")).data.id_alojamiento
    with pytest.raises(AlojamientoDuplicadoError):
        actualizar.ejecutar(segundo, DATOS_VALIDOS)


def test_editar_alojamiento_inexistente(actualizar) -> None:
    with pytest.raises(AlojamientoNoEncontradoError, match="^No existe un alojamiento con el identificador indicado$"):
        actualizar.ejecutar("9999", DATOS_VALIDOS)


@pytest.mark.parametrize("id_alojamiento", ["abc", "0", "-1", "1.5", "", True, 0])
def test_editar_con_identificador_invalido(actualizar, id_alojamiento) -> None:
    with pytest.raises(IdentificadorAlojamientoInvalidoError):
        actualizar.ejecutar(id_alojamiento, DATOS_VALIDOS)


def test_editar_aplica_las_mismas_validaciones(registrar, actualizar) -> None:
    id_alojamiento = registrar.ejecutar(DATOS_VALIDOS).data.id_alojamiento
    with pytest.raises(DatosAlojamientoInvalidosError, match="al menos un tipo de habitación"):
        actualizar.ejecutar(id_alojamiento, replace(DATOS_VALIDOS, habitaciones=[]))
    with pytest.raises(MunicipioHabilitadoNoEncontradoError):
        actualizar.ejecutar(id_alojamiento, replace(DATOS_VALIDOS, id_municipio=63130))


def test_falla_de_base_de_datos_al_editar(registrar, alojamientos, valores) -> None:
    id_alojamiento = registrar.ejecutar(DATOS_VALIDOS).data.id_alojamiento
    def caer(*_):
        raise ConnectionError("BD no disponible")
    alojamientos.actualizar = caer

    caso = ActualizarAlojamientoUseCase(alojamientos, territorios_de_prueba(), valores)
    with pytest.raises(PersistenciaAlojamientoError, match="^No fue posible actualizar el alojamiento$"):
        caso.ejecutar(id_alojamiento, DATOS_VALIDOS)


def test_tipos_de_habitacion_sembrados(valores) -> None:
    codigos = [v.codigo for v in valores.listar(TIPO_HABITACION)]
    assert codigos == ["SENCILLA", "FAMILIAR", "DOBLE", "TRIPLE"]
