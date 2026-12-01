from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.destino import Destino
from app.domain.entities.paquete_turistico import PaqueteTuristico
from app.domain.exceptions.distintivos_paquete import PersistenciaDistintivosError
from app.domain.exceptions.paquete_turistico import IdentificadorPaqueteInvalidoError
from app.domain.exceptions.recomendaciones_paquete import (
    PaquetePublicadoNoEncontradoError,
)
from app.domain.models.distintivos_paquete import icono_de_distintivo
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_destinos_geograficos import (
    CargarDestinosGeograficosUseCase,
)
from app.services.use_cases.cargar_paquetes_demostracion import CargarPaquetesDemostracion
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.consultar_distintivos_paquete import (
    ConsultarDistintivosPaqueteUseCase,
)


PAQUETE = PaqueteTuristico(
    id_paquete=301,
    nombre="Aventura",
    descripcion="",
    id_destino=15,
    categoria="AVENTURA",
    nivel_exigencia="MEDIO",
    fecha_inicio=date(2027, 4, 9),
    fecha_fin=date(2027, 4, 12),
    cupo_maximo=20,
    condiciones="",
    estado="PUBLICADO",
)


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_TURISMO: AVENTURA, ECOTURISMO, CULTURAL y GASTRONOMICO activos."""
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(InMemoryCategoriaParametroRepository(), repo).ejecutar()
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(15, "Reserva", 63690, tipos_turismo=["AVENTURA", "ECOTURISMO"]))
    repo.crear_si_no_existe(Destino(17, "Sin tipos", 63690))
    repo.crear_si_no_existe(Destino(18, "Inactivo", 63690, tipos_turismo=["CULTURAL"], activo=False))
    return repo


@pytest.fixture
def paquetes() -> InMemoryPaqueteTuristicoRepository:
    repo = InMemoryPaqueteTuristicoRepository()
    repo.crear_si_no_existe(PAQUETE)
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=302, nombre="Gastro", categoria="GASTRONOMICO"))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=303, nombre="Borrador", estado="BORRADOR"))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=304, nombre="Sin tipos", id_destino=17))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=305, nombre="Destino inactivo", id_destino=18))
    repo.crear_si_no_existe(replace(PAQUETE, id_paquete=306, nombre="Sin destino", id_destino=999))
    return repo


@pytest.fixture
def caso(paquetes, destinos, valores) -> ConsultarDistintivosPaqueteUseCase:
    return ConsultarDistintivosPaqueteUseCase(paquetes, destinos, valores)


def distintivos(respuesta) -> list[tuple[str, str, str]]:
    return [(d.codigo, d.nombre, d.icono) for d in respuesta.data.distintivos]


def desactivar(valores, codigo: str) -> None:
    valor = next(v for v in valores.listar("TIPO_TURISMO") if v.codigo == codigo)
    valores.actualizar_estado("TIPO_TURISMO", valor.id, False)


# ── Unión sin repetidos de categoría y tipos de turismo ─────────────────


def test_union_sin_repetidos(caso) -> None:
    respuesta = caso.ejecutar("301")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de distintivos exitosa"
    assert (respuesta.data.id_paquete, respuesta.data.total) == (301, 2)
    assert distintivos(respuesta) == [
        ("AVENTURA", "Aventura", "montana"),
        ("ECOTURISMO", "Ecoturismo", "hoja"),
    ]


def test_primero_la_categoria_y_luego_los_tipos_del_destino(caso) -> None:
    assert [d.codigo for d in caso.ejecutar(302).data.distintivos] == ["GASTRONOMICO", "AVENTURA", "ECOTURISMO"]


def test_destino_sin_tipos_deja_solo_la_categoria(caso) -> None:
    assert [d.codigo for d in caso.ejecutar(304).data.distintivos] == ["AVENTURA"]


def test_destino_inactivo_conserva_sus_tipos(caso) -> None:
    assert [d.codigo for d in caso.ejecutar(305).data.distintivos] == ["AVENTURA", "CULTURAL"]


def test_destino_inexistente_deja_solo_la_categoria(caso) -> None:
    assert [d.codigo for d in caso.ejecutar(306).data.distintivos] == ["AVENTURA"]


def test_compara_sin_distinguir_mayusculas(paquetes, destinos, valores) -> None:
    destinos.crear_si_no_existe(Destino(19, "Minúsculas", 63690, tipos_turismo=["aventura", "Cultural"]))
    paquetes.crear_si_no_existe(replace(PAQUETE, id_paquete=307, nombre="Mixto", id_destino=19))
    caso = ConsultarDistintivosPaqueteUseCase(paquetes, destinos, valores)
    assert [d.codigo for d in caso.ejecutar(307).data.distintivos] == ["AVENTURA", "CULTURAL"]


# ── Ícono configurado y genérico ────────────────────────────────────────


@pytest.mark.parametrize(
    ("codigo", "icono"),
    [("AVENTURA", "montana"), ("ecoturismo", "hoja"), ("CULTURAL", "museo"), ("BIENESTAR", "etiqueta")],
)
def test_icono_por_codigo(codigo, icono) -> None:
    assert icono_de_distintivo(codigo) == icono


def test_tipo_nuevo_sin_icono_usa_el_generico(paquetes, destinos, valores) -> None:
    valores.crear(categoria="TIPO_TURISMO", codigo="BIENESTAR", nombre="Bienestar", descripcion="Bienestar", orden=9)
    destinos.crear_si_no_existe(Destino(20, "Spa", 63690, tipos_turismo=["BIENESTAR"]))
    paquetes.crear_si_no_existe(replace(PAQUETE, id_paquete=308, nombre="Spa", id_destino=20))
    respuesta = ConsultarDistintivosPaqueteUseCase(paquetes, destinos, valores).ejecutar(308)
    assert ("BIENESTAR", "Bienestar", "etiqueta") in distintivos(respuesta)


# ── Sin distintivos ─────────────────────────────────────────────────────


def test_sin_distintivos_cuando_los_codigos_no_estan_activos(caso, valores) -> None:
    desactivar(valores, "AVENTURA")
    desactivar(valores, "ECOTURISMO")
    respuesta = caso.ejecutar(301)

    assert respuesta.success is False
    assert respuesta.mensaje == "El paquete no tiene distintivos asignados"
    assert (respuesta.data.id_paquete, respuesta.data.total, respuesta.data.distintivos) == (301, 0, [])


def test_un_codigo_desactivado_deja_de_mostrarse(caso, valores) -> None:
    desactivar(valores, "ECOTURISMO")
    assert [d.codigo for d in caso.ejecutar(301).data.distintivos] == ["AVENTURA"]


# ── 400 / 404 / 503 ─────────────────────────────────────────────────────


@pytest.mark.parametrize("id_paquete", [303, 9999])
def test_borrador_o_inexistente(caso, id_paquete) -> None:
    with pytest.raises(PaquetePublicadoNoEncontradoError):
        caso.ejecutar(id_paquete)


@pytest.mark.parametrize("id_paquete", ["abc", "0", "-1", True])
def test_identificador_invalido(caso, id_paquete) -> None:
    with pytest.raises(IdentificadorPaqueteInvalidoError, match="^El identificador del paquete no es válido$"):
        caso.ejecutar(id_paquete)


@pytest.mark.parametrize(
    ("repositorio", "metodo"),
    [("paquetes", "obtener_por_id"), ("destinos", "obtener_por_id"), ("valores", "listar_activos")],
)
def test_falla_de_base_de_datos(paquetes, destinos, valores, repositorio, metodo) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr({"paquetes": paquetes, "destinos": destinos, "valores": valores}[repositorio], metodo, caer)

    with pytest.raises(PersistenciaDistintivosError, match="^No fue posible consultar los distintivos del paquete$"):
        ConsultarDistintivosPaqueteUseCase(paquetes, destinos, valores).ejecutar(301)


# ── Datos de demostración ───────────────────────────────────────────────


def test_datos_de_demostracion(valores) -> None:
    paquetes, destinos = InMemoryPaqueteTuristicoRepository(), InMemoryDestinoRepository()
    CargarPaquetesDemostracion(paquetes).ejecutar()
    CargarDestinosGeograficosUseCase(destinos, InMemoryTerritorioRepository()).ejecutar()
    caso = ConsultarDistintivosPaqueteUseCase(paquetes, destinos, valores)

    assert [d.codigo for d in caso.ejecutar(301).data.distintivos] == ["AVENTURA", "ECOTURISMO"]
    with pytest.raises(PaquetePublicadoNoEncontradoError):
        caso.ejecutar(303)  # BORRADOR
