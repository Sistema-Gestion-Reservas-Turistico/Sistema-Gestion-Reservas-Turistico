import re
from dataclasses import replace

import pytest

from app.domain.entities.destino import Destino
from app.domain.entities.ruta_transporte import ParadaRuta, RutaTransporte
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.mapa_ruta import (
    IdentificadorRutaInvalidoError,
    RutaNoEncontradaError,
)
from app.domain.exceptions.ruta_transporte import (
    DatosRutaInvalidosError,
    PersistenciaRutaError,
    RutaDuplicadaError,
)
from app.domain.models.ruta_transporte import ParadaCreate, RutaCreate
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_ruta_transporte_repository import (
    InMemoryRutaTransporteRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_transporte import (
    CargarParametrosTransporte,
)
from app.services.use_cases.gestionar_ruta_transporte import (
    ActualizarRutaUseCase,
    RegistrarRutaUseCase,
)
from app.services.use_cases.listar_parametros_transporte import TIPO_PARADA


TERMINAL = ParadaCreate(1, "Terminal de Armenia", "ORIGEN", 4.5339, -75.6811, "07:00", True)
MIRADOR = ParadaCreate(2, "Mirador de Boquía", "ATRACTIVO", 4.6105, -75.6156, "07:35", False)
RESERVA = ParadaCreate(3, "Reserva Natural Demo", "DESTINO", 4.6372, -75.5712, "08:00", False)
DATOS_VALIDOS = RutaCreate(
    nombre="Armenia - Salento", id_destino=15, paradas=[TERMINAL, MIRADOR, RESERVA]
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosTransporte(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(id_destino=15, nombre="Activo", id_municipio=63690))
    repo.crear_si_no_existe(Destino(id_destino=17, nombre="Otro", id_municipio=63690))
    repo.crear_si_no_existe(Destino(id_destino=16, nombre="Inactivo", id_municipio=63130, activo=False))
    return repo


@pytest.fixture
def rutas() -> InMemoryRutaTransporteRepository:
    return InMemoryRutaTransporteRepository()


@pytest.fixture
def registrar(rutas, destinos, valores) -> RegistrarRutaUseCase:
    return RegistrarRutaUseCase(rutas, destinos, valores)


@pytest.fixture
def actualizar(rutas, destinos, valores) -> ActualizarRutaUseCase:
    return ActualizarRutaUseCase(rutas, destinos, valores)


# ── Entidad ─────────────────────────────────────────────────────────────


def test_totales_de_la_ruta() -> None:
    ruta = RutaTransporte(
        1, "Ruta", id_destino=15,
        paradas=(ParadaRuta(1, "A", es_punto_abordaje=True), ParadaRuta(2, "B"), ParadaRuta(3, "C", es_punto_abordaje=True)),
    )
    assert (ruta.total_paradas, ruta.puntos_abordaje, ruta.estado) == (3, 2, "ACTIVA")


def test_mismo_nombre_y_destino() -> None:
    base = RutaTransporte(1, "Armenia - Salento", id_destino=15)
    assert replace(base, id_ruta=2, nombre=" armenia  -  SALENTO ").tiene_mismo_nombre_y_destino(base)
    assert not replace(base, id_destino=17).tiene_mismo_nombre_y_destino(base)
    # Las rutas sin destino (demostración HU-26) nunca chocan.
    sin_destino = RutaTransporte(44, "Armenia - Salento")
    assert not sin_destino.tiene_mismo_nombre_y_destino(replace(sin_destino, id_ruta=45))


# ── Registro ────────────────────────────────────────────────────────────


def test_registra_ruta_activa(registrar, rutas) -> None:
    respuesta = registrar.ejecutar(DATOS_VALIDOS)

    assert respuesta.mensaje == "Ruta registrada exitosamente"
    data = respuesta.data
    assert (data.id_ruta, data.nombre, data.id_destino) == (1, "Armenia - Salento", 15)
    assert (data.total_paradas, data.puntos_abordaje, data.estado) == (3, 1, "ACTIVA")

    guardada = rutas.obtener_por_id(1)
    assert guardada.id_vehiculo is None
    assert [p.nombre for p in guardada.paradas] == ["Terminal de Armenia", "Mirador de Boquía", "Reserva Natural Demo"]
    assert guardada.paradas[0].hora_programada == "07:00"


def test_acepta_paradas_desordenadas_y_normaliza_tipos(registrar, rutas) -> None:
    datos = replace(
        DATOS_VALIDOS,
        paradas=[replace(RESERVA, tipo_parada="destino"), TERMINAL, replace(MIRADOR, hora_programada=None)],
    )
    id_ruta = registrar.ejecutar(datos).data.id_ruta
    paradas = rutas.obtener_por_id(id_ruta).paradas
    assert [p.orden for p in paradas] == [1, 2, 3]
    assert paradas[2].tipo_parada == "DESTINO"
    assert paradas[1].hora_programada is None


def test_ids_continuan_despues_de_las_rutas_existentes(registrar, rutas) -> None:
    rutas.crear_si_no_existe(RutaTransporte(44, "Armenia - Salento"))
    assert registrar.ejecutar(DATOS_VALIDOS).data.id_ruta == 45


@pytest.mark.parametrize(
    ("paradas", "mensaje"),
    [
        (None, "La ruta debe tener al menos dos paradas con coordenadas válidas"),
        ([], "La ruta debe tener al menos dos paradas con coordenadas válidas"),
        ([TERMINAL], "La ruta debe tener al menos dos paradas con coordenadas válidas"),
        ([TERMINAL, replace(RESERVA, orden=3)], "El orden de las paradas debe ser consecutivo empezando en 1"),
        ([TERMINAL, replace(MIRADOR, orden=1)], "El orden de las paradas debe ser consecutivo empezando en 1"),
        ([replace(TERMINAL, orden=0), MIRADOR], "El orden de las paradas debe ser consecutivo empezando en 1"),
        ([replace(TERMINAL, orden=None), MIRADOR], "El orden de las paradas debe ser consecutivo empezando en 1"),
        ([replace(TERMINAL, es_punto_abordaje=False), MIRADOR], "Al menos una parada debe ser punto de abordaje"),
        ([replace(TERMINAL, es_punto_abordaje=None), MIRADOR], "Al menos una parada debe ser punto de abordaje"),
        ([TERMINAL, replace(MIRADOR, nombre=" ")], "Cada parada debe tener un nombre"),
        ([TERMINAL, replace(MIRADOR, tipo_parada=None)], "Cada parada debe indicar el tipo de parada"),
        ([TERMINAL, replace(MIRADOR, latitud=None)], "Cada parada debe tener latitud y longitud"),
        ([TERMINAL, replace(MIRADOR, longitud=None)], "Cada parada debe tener latitud y longitud"),
        ([TERMINAL, replace(MIRADOR, latitud=90.5)], "La latitud de cada parada debe estar entre -90 y 90"),
        ([TERMINAL, replace(MIRADOR, latitud=float("nan"))], "La latitud de cada parada debe estar entre -90 y 90"),
        ([TERMINAL, replace(MIRADOR, longitud=-180.1)], "La longitud de cada parada debe estar entre -180 y 180"),
        ([TERMINAL, replace(MIRADOR, hora_programada="7:35")], "La hora programada debe tener el formato HH:MM (24 horas)"),
        ([TERMINAL, replace(MIRADOR, hora_programada="24:00")], "La hora programada debe tener el formato HH:MM (24 horas)"),
        ([TERMINAL, replace(MIRADOR, tipo_parada="AEROPUERTO")], "El tipo de parada AEROPUERTO no es un valor activo de la categoría TIPO_PARADA"),
    ],
)
def test_paradas_invalidas(registrar, paradas, mensaje) -> None:
    with pytest.raises(DatosRutaInvalidosError, match=f"^{re.escape(mensaje)}$"):
        registrar.ejecutar(replace(DATOS_VALIDOS, paradas=paradas))


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"nombre": None}, "El nombre de la ruta es obligatorio"),
        ({"nombre": "  "}, "El nombre de la ruta es obligatorio"),
        ({"id_destino": None}, "El identificador del destino es obligatorio"),
        ({"id_destino": -2}, "El identificador del destino debe ser un entero positivo"),
    ],
)
def test_datos_de_la_ruta_invalidos(registrar, cambios, mensaje) -> None:
    with pytest.raises(DatosRutaInvalidosError, match=f"^{re.escape(mensaje)}$"):
        registrar.ejecutar(replace(DATOS_VALIDOS, **cambios))


def test_limites_de_coordenadas_son_validos(registrar) -> None:
    paradas = [replace(TERMINAL, latitud=-90.0, longitud=180.0), replace(MIRADOR, latitud=90.0, longitud=-180.0)]
    assert registrar.ejecutar(replace(DATOS_VALIDOS, paradas=paradas)).data.total_paradas == 2


def test_tipo_de_parada_inactivo_es_rechazado(registrar, valores) -> None:
    atractivo = next(v for v in valores.listar(TIPO_PARADA) if v.codigo == "ATRACTIVO")
    valores.actualizar_estado(TIPO_PARADA, atractivo.id, False)
    with pytest.raises(DatosRutaInvalidosError, match="ATRACTIVO no es un valor activo"):
        registrar.ejecutar(DATOS_VALIDOS)


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo(registrar, id_destino) -> None:
    with pytest.raises(DestinoActivoNoEncontradoError):
        registrar.ejecutar(replace(DATOS_VALIDOS, id_destino=id_destino))


def test_mismo_nombre_para_el_mismo_destino_es_duplicado(registrar) -> None:
    registrar.ejecutar(DATOS_VALIDOS)
    with pytest.raises(RutaDuplicadaError, match="^Ya existe una ruta con el mismo nombre para el destino$"):
        registrar.ejecutar(replace(DATOS_VALIDOS, nombre="ARMENIA - SALENTO"))
    # Mismo nombre para otro destino sí se permite.
    assert registrar.ejecutar(replace(DATOS_VALIDOS, id_destino=17)).data.id_ruta == 2


@pytest.mark.parametrize("metodo", ["crear", "obtener_por_id", "listar_activos"])
def test_falla_de_base_de_datos_al_registrar(rutas, destinos, valores, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    objetivo = {"crear": rutas, "obtener_por_id": destinos, "listar_activos": valores}[metodo]
    setattr(objetivo, metodo, caer)

    caso = RegistrarRutaUseCase(rutas, destinos, valores)
    with pytest.raises(PersistenciaRutaError, match="^No fue posible registrar la ruta$"):
        caso.ejecutar(DATOS_VALIDOS)


# ── Edición ─────────────────────────────────────────────────────────────


def test_edicion_conserva_vehiculo_asignado_y_estado(actualizar, rutas) -> None:
    rutas.crear_si_no_existe(
        RutaTransporte(44, "Armenia - Salento", id_vehiculo=1, estado="INACTIVA")
    )

    respuesta = actualizar.ejecutar("44", replace(DATOS_VALIDOS, nombre="Armenia - Salento express", paradas=[TERMINAL, MIRADOR]))

    assert respuesta.mensaje == "Ruta actualizada exitosamente"
    assert (respuesta.data.id_ruta, respuesta.data.nombre) == (44, "Armenia - Salento express")
    assert (respuesta.data.total_paradas, respuesta.data.estado) == (2, "INACTIVA")
    editada = rutas.obtener_por_id(44)
    assert editada.id_vehiculo == 1  # la asignación (HU-25) no cambia
    assert editada.id_destino == 15


def test_editar_con_su_propio_nombre_no_es_duplicado(registrar, actualizar) -> None:
    id_ruta = registrar.ejecutar(DATOS_VALIDOS).data.id_ruta
    assert actualizar.ejecutar(id_ruta, DATOS_VALIDOS).data.id_ruta == id_ruta


def test_editar_con_nombre_de_otra_ruta_es_duplicado(registrar, actualizar) -> None:
    registrar.ejecutar(DATOS_VALIDOS)
    otra = registrar.ejecutar(replace(DATOS_VALIDOS, nombre="Otra ruta")).data.id_ruta
    with pytest.raises(RutaDuplicadaError):
        actualizar.ejecutar(otra, DATOS_VALIDOS)


def test_editar_ruta_inexistente(actualizar) -> None:
    with pytest.raises(RutaNoEncontradaError, match="^No existe una ruta con el identificador indicado$"):
        actualizar.ejecutar("9999", DATOS_VALIDOS)


@pytest.mark.parametrize("id_ruta", ["abc", "0", "-1", "4.4", "", True])
def test_editar_con_identificador_invalido(actualizar, id_ruta) -> None:
    with pytest.raises(IdentificadorRutaInvalidoError):
        actualizar.ejecutar(id_ruta, DATOS_VALIDOS)


def test_editar_aplica_las_mismas_validaciones(registrar, actualizar) -> None:
    id_ruta = registrar.ejecutar(DATOS_VALIDOS).data.id_ruta
    with pytest.raises(DatosRutaInvalidosError, match="al menos dos paradas"):
        actualizar.ejecutar(id_ruta, replace(DATOS_VALIDOS, paradas=[TERMINAL]))
    with pytest.raises(DestinoActivoNoEncontradoError):
        actualizar.ejecutar(id_ruta, replace(DATOS_VALIDOS, id_destino=16))


def test_falla_de_base_de_datos_al_editar(registrar, rutas, destinos, valores) -> None:
    id_ruta = registrar.ejecutar(DATOS_VALIDOS).data.id_ruta
    def caer(*_):
        raise ConnectionError("BD no disponible")
    rutas.actualizar = caer

    caso = ActualizarRutaUseCase(rutas, destinos, valores)
    with pytest.raises(PersistenciaRutaError, match="^No fue posible actualizar la ruta$"):
        caso.ejecutar(id_ruta, DATOS_VALIDOS)


def test_tipos_de_parada_sembrados(valores) -> None:
    assert [v.codigo for v in valores.listar(TIPO_PARADA)] == ["ORIGEN", "INTERMEDIA", "ATRACTIVO", "DESTINO"]
