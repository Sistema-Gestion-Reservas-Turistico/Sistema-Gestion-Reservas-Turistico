from dataclasses import replace

import pytest

from app.domain.entities.destino import Destino
from app.domain.exceptions.ficha_destino import DestinoActivoNoEncontradoError
from app.domain.exceptions.paquete_turistico import (
    DatosPaqueteInvalidosError,
    PaqueteDuplicadoError,
    PersistenciaPaqueteError,
)
from app.domain.models.paquete_turistico import (
    NIVEL_EXIGENCIA,
    TIPO_TURISMO,
    EstructurarPaqueteCreate,
)
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.estructurar_paquete_turistico import (
    EstructurarPaqueteTuristicoUseCase,
)


DATOS_VALIDOS = EstructurarPaqueteCreate(
    nombre="Aventura en el Eje Cafetero",
    descripcion="Recorrido por fincas cafeteras",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio="2027-02-05",
    fecha_fin="2027-02-08",
    cupo_maximo=30,
    condiciones="Edad mínima 12 años",
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    return InMemoryPaqueteTuristicoRepository()


@pytest.fixture
def caso(paquetes, valores) -> EstructurarPaqueteTuristicoUseCase:
    destinos = InMemoryDestinoRepository()
    destinos.crear_si_no_existe(Destino(id_destino=15, nombre="Activo", id_municipio=63130))
    destinos.crear_si_no_existe(
        Destino(id_destino=16, nombre="Inactivo", id_municipio=63130, activo=False)
    )
    return EstructurarPaqueteTuristicoUseCase(paquetes, destinos, valores)


def test_crea_paquete_en_borrador_con_duracion_calculada(caso, paquetes) -> None:
    respuesta = caso.ejecutar(DATOS_VALIDOS)

    assert respuesta.mensaje == "Paquete turístico estructurado exitosamente"
    assert respuesta.success is True
    assert respuesta.data.estado == "BORRADOR"
    assert respuesta.data.duracion_dias == 4
    assert respuesta.data.fecha_inicio == "2027-02-05"
    guardado = paquetes.obtener_por_id(respuesta.data.id_paquete)
    assert guardado.condiciones == "Edad mínima 12 años"
    assert guardado.visible_para_clientes is False


def test_normaliza_codigos_de_parametros(caso) -> None:
    respuesta = caso.ejecutar(replace(DATOS_VALIDOS, categoria="aventura", nivel_exigencia=" medio "))
    assert (respuesta.data.categoria, respuesta.data.nivel_exigencia) == ("AVENTURA", "MEDIO")


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"fecha_inicio": None, "fecha_fin": None}, "Las fechas de inicio y fin son obligatorias"),
        ({"fecha_inicio": None}, "Las fechas de inicio y fin son obligatorias"),
        ({"fecha_fin": "  "}, "Las fechas de inicio y fin son obligatorias"),
        ({"fecha_fin": "2027-02-04"}, "La fecha de fin no puede ser anterior a la fecha de inicio"),
        ({"fecha_inicio": "05/02/2027"}, "La fecha de inicio debe tener el formato YYYY-MM-DD"),
        ({"fecha_fin": "2027-02-30"}, "La fecha de fin debe tener el formato YYYY-MM-DD"),
        ({"cupo_maximo": 0}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"cupo_maximo": -5}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"cupo_maximo": None}, "El cupo máximo debe ser un entero mayor a 0"),
        ({"nombre": "   "}, "El nombre del paquete es obligatorio"),
        ({"id_destino": None}, "El identificador del destino es obligatorio"),
        ({"id_destino": 0}, "El identificador del destino debe ser un entero positivo"),
        ({"categoria": None}, "La categoría es obligatoria"),
        ({"nivel_exigencia": ""}, "El nivel de exigencia es obligatorio"),
        ({"categoria": "PLAYA"}, "La categoría indicada no es un valor activo de tipo de turismo"),
        ({"nivel_exigencia": "EXTREMO"}, "El nivel de exigencia indicado no es un valor activo"),
    ],
)
def test_datos_invalidos(caso, cambios, mensaje) -> None:
    with pytest.raises(DatosPaqueteInvalidosError, match=f"^{mensaje}$"):
        caso.ejecutar(replace(DATOS_VALIDOS, **cambios))


def test_valor_de_parametro_inactivo_es_rechazado(caso, valores) -> None:
    for categoria, codigo in ((TIPO_TURISMO, "AVENTURA"), (NIVEL_EXIGENCIA, "MEDIO")):
        valor = next(v for v in valores.listar(categoria) if v.codigo == codigo)
        valores.actualizar_estado(categoria, valor.id, False)

    with pytest.raises(DatosPaqueteInvalidosError, match="tipo de turismo"):
        caso.ejecutar(DATOS_VALIDOS)
    with pytest.raises(DatosPaqueteInvalidosError, match="nivel de exigencia"):
        caso.ejecutar(replace(DATOS_VALIDOS, categoria="CULTURAL"))


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo(caso, id_destino) -> None:
    with pytest.raises(DestinoActivoNoEncontradoError):
        caso.ejecutar(replace(DATOS_VALIDOS, id_destino=id_destino))


def test_mismo_nombre_y_fechas_es_duplicado(caso) -> None:
    caso.ejecutar(DATOS_VALIDOS)
    with pytest.raises(PaqueteDuplicadoError):
        caso.ejecutar(replace(DATOS_VALIDOS, nombre="AVENTURA EN EL EJE CAFETERO"))
    # Mismo nombre con otras fechas sí se permite.
    caso.ejecutar(replace(DATOS_VALIDOS, fecha_inicio="2027-03-05", fecha_fin="2027-03-08"))


def test_fallo_del_repositorio_es_error_de_persistencia(valores) -> None:
    class RepositorioCaido(InMemoryPaqueteTuristicoRepository):
        def crear(self, paquete):
            raise ConnectionError("BD no disponible")

    destinos = InMemoryDestinoRepository()
    destinos.crear_si_no_existe(Destino(id_destino=15, nombre="Activo", id_municipio=63130))
    caso = EstructurarPaqueteTuristicoUseCase(RepositorioCaido(), destinos, valores)

    with pytest.raises(PersistenciaPaqueteError, match="No fue posible estructurar el paquete turístico"):
        caso.ejecutar(DATOS_VALIDOS)


def test_carga_de_parametros_es_idempotente() -> None:
    categorias = InMemoryCategoriaParametroRepository()
    valores = InMemoryValoresCategoriaRepository()
    carga = CargarParametrosPaquetes(categorias, valores)
    carga.ejecutar()
    carga.ejecutar()

    assert [c.clave for c in categorias.listar()] == [TIPO_TURISMO, NIVEL_EXIGENCIA]
    assert [v.codigo for v in valores.listar(NIVEL_EXIGENCIA)] == ["BAJO", "MEDIO", "ALTO"]
    assert len(valores.listar(TIPO_TURISMO)) == 4
