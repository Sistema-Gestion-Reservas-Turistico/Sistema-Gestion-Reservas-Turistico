from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.destino import Destino
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.exceptions.catalogo_paquetes import (
    CategoriaCatalogoInexistenteError,
    PersistenciaCatalogoPaquetesError,
)
from app.domain.models.paquete_turistico import TIPO_TURISMO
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
from app.services.use_cases.cargar_paquetes_demostracion import (
    CargarPaquetesDemostracion,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.consultar_catalogo_paquetes import (
    ConsultarCatalogoPaquetesUseCase,
)


BASE = PaqueteTuristico(
    id_paquete=1,
    nombre="Aventura en el Eje Cafetero",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 2, 5),
    fecha_fin=date(2027, 2, 8),
    cupo_maximo=30,
    condiciones="",
    estado="PUBLICADO",
    precio=23205000,
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(id_destino=15, nombre="Reserva Natural Demo", id_municipio=63690))
    return repo


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    repo = InMemoryPaqueteTuristicoRepository()
    for paquete in (
        BASE,
        replace(BASE, id_paquete=2, nombre="Cocora", fecha_inicio=date(2027, 1, 10), fecha_fin=date(2027, 1, 11)),
        replace(BASE, id_paquete=3, nombre="Borrador", estado="BORRADOR"),
        replace(BASE, id_paquete=4, nombre="Sabores", categoria="GASTRONOMICO", nivel_exigencia="BAJO"),
    ):
        repo.crear_si_no_existe(paquete)
    return repo


@pytest.fixture
def caso(paquetes, destinos, valores) -> ConsultarCatalogoPaquetesUseCase:
    return ConsultarCatalogoPaquetesUseCase(paquetes, destinos, valores)


def test_filtra_por_categoria_y_excluye_borradores(caso) -> None:
    respuesta = caso.ejecutar("AVENTURA")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta del catálogo de paquetes exitosa"
    assert respuesta.data.categoria == "AVENTURA"
    assert respuesta.data.total == 2
    # Ordenados por fecha de inicio; el borrador (id 3) no aparece.
    assert [p.id_paquete for p in respuesta.data.paquetes] == [2, 1]
    assert {p.categoria for p in respuesta.data.paquetes} == {"AVENTURA"}


def test_arma_cada_paquete_del_catalogo(caso) -> None:
    item = next(p for p in caso.ejecutar("AVENTURA").data.paquetes if p.id_paquete == 1)
    assert item.nombre == "Aventura en el Eje Cafetero"
    assert (item.categoria, item.nivel_exigencia) == ("AVENTURA", "MEDIO")
    assert item.destino == "Reserva Natural Demo"
    assert (item.duracion_dias, item.fecha_inicio, item.precio) == (4, "2027-02-05", 23205000)


@pytest.mark.parametrize("categoria", ["aventura", " Aventura "])
def test_categoria_no_distingue_mayusculas(caso, categoria) -> None:
    respuesta = caso.ejecutar(categoria)
    assert (respuesta.data.categoria, respuesta.data.total) == ("AVENTURA", 2)


@pytest.mark.parametrize("categoria", [None, "", "   "])
def test_sin_categoria_devuelve_todos_los_publicados(caso, categoria) -> None:
    respuesta = caso.ejecutar(categoria)
    assert respuesta.success is True
    assert respuesta.data.categoria is None
    assert respuesta.data.total == 3
    assert 3 not in [p.id_paquete for p in respuesta.data.paquetes]


def test_categoria_sin_paquetes_publicados(caso) -> None:
    respuesta = caso.ejecutar("ECOTURISMO")

    assert respuesta.success is False
    assert respuesta.mensaje == "No existen paquetes publicados para la categoría indicada"
    assert (respuesta.data.categoria, respuesta.data.total, respuesta.data.paquetes) == ("ECOTURISMO", 0, [])


def test_catalogo_vacio_sin_categoria(destinos, valores) -> None:
    caso = ConsultarCatalogoPaquetesUseCase(InMemoryPaqueteTuristicoRepository(), destinos, valores)
    respuesta = caso.ejecutar()
    assert respuesta.success is False
    assert respuesta.mensaje == "No existen paquetes publicados"
    assert respuesta.data.total == 0


@pytest.mark.parametrize("categoria", ["SUBMARINO", "BAJO"])
def test_categoria_inexistente(caso, categoria) -> None:
    # BAJO existe, pero en NIVEL_EXIGENCIA, no en TIPO_TURISMO.
    with pytest.raises(CategoriaCatalogoInexistenteError, match="^La categoría indicada no existe en el catálogo de parámetros$"):
        caso.ejecutar(categoria)


def test_categoria_inactiva_es_rechazada(caso, valores) -> None:
    aventura = next(v for v in valores.listar(TIPO_TURISMO) if v.codigo == "AVENTURA")
    valores.actualizar_estado(TIPO_TURISMO, aventura.id, False)
    with pytest.raises(CategoriaCatalogoInexistenteError):
        caso.ejecutar("AVENTURA")


def test_destino_inexistente_deja_nombre_vacio(paquetes, valores) -> None:
    caso = ConsultarCatalogoPaquetesUseCase(paquetes, InMemoryDestinoRepository(), valores)
    assert caso.ejecutar("GASTRONOMICO").data.paquetes[0].destino == ""


@pytest.mark.parametrize("repositorio", ["paquetes", "destinos", "valores"])
def test_falla_de_base_de_datos(paquetes, destinos, valores, repositorio) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    objetivo, metodo = {
        "paquetes": (paquetes, "listar"),
        "destinos": (destinos, "obtener_por_id"),
        "valores": (valores, "listar_activos"),
    }[repositorio]
    setattr(objetivo, metodo, caer)

    caso = ConsultarCatalogoPaquetesUseCase(paquetes, destinos, valores)
    with pytest.raises(PersistenciaCatalogoPaquetesError, match="^No fue posible consultar el catálogo de paquetes$"):
        caso.ejecutar("AVENTURA")


def test_paquetes_de_demostracion_son_idempotentes_y_no_ocupan_ids_nuevos() -> None:
    repo = InMemoryPaqueteTuristicoRepository()
    carga = CargarPaquetesDemostracion(repo)
    carga.ejecutar()
    carga.ejecutar()

    assert sorted(p.id_paquete for p in repo.listar()) == [301, 302, 303]
    assert [p.estado for p in sorted(repo.listar(), key=lambda p: p.id_paquete)] == ["PUBLICADO", "PUBLICADO", "BORRADOR"]
    # Los paquetes nuevos (HU-46) siguen empezando en 1.
    assert repo.crear(replace(BASE, id_paquete=0, estado="BORRADOR")).id_paquete == 1
