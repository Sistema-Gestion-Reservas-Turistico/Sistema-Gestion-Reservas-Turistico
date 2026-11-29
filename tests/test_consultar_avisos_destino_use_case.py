from datetime import date

import pytest

from app.domain.entities.destino import AvisoDestino, Destino
from app.domain.exceptions.avisos_destino import PersistenciaAvisosDestinoError
from app.domain.exceptions.ficha_destino import (
    DestinoActivoNoEncontradoError,
    IdentificadorDestinoInvalidoError,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.services.use_cases.cargar_destinos_geograficos import (
    CargarDestinosGeograficosUseCase,
)
from app.services.use_cases.consultar_avisos_destino import (
    ConsultarAvisosDestinoUseCase,
    hoy_en_colombia,
)


HOY = date(2026, 11, 29)
VENCIDO = AvisoDestino(6, "ALERTA", "Mirador cerrado", date(2026, 1, 15), date(2026, 3, 31))
VIGENTE = AvisoDestino(7, "RESTRICCION", "Acceso limitado a 50 personas por día en el sendero principal.", date(2026, 10, 1), date(2026, 12, 31))
FUTURO = AvisoDestino(8, "ALERTA", "Temporada de lluvias", date(2027, 4, 1), date(2027, 5, 31))
SIN_FIN = AvisoDestino(9, "ALERTA", "Vía en obras", date(2026, 11, 1), None)
SIN_INICIO = AvisoDestino(5, "RESTRICCION", "Prohibido fumar", None, date(2027, 1, 1))


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    repo = InMemoryDestinoRepository()
    repo.crear_si_no_existe(Destino(15, "Reserva Natural Demo", 63690, estado_destino="RESTRINGIDO",
                                    avisos=(VENCIDO, VIGENTE, FUTURO)))
    repo.crear_si_no_existe(Destino(17, "Abierto sin avisos vigentes", 63690, avisos=(VENCIDO, FUTURO)))
    repo.crear_si_no_existe(Destino(18, "Cerrado", 63690, estado_destino="CERRADO"))
    repo.crear_si_no_existe(Destino(16, "Inactivo", 63690, activo=False, avisos=(VIGENTE,)))
    return repo


@pytest.fixture
def caso(destinos) -> ConsultarAvisosDestinoUseCase:
    return ConsultarAvisosDestinoUseCase(destinos, hoy=lambda: HOY)


# ── Filtro por vigencia ─────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("aviso", "esperado"),
    [
        (VENCIDO, False),
        (VIGENTE, True),
        (FUTURO, False),
        (SIN_FIN, True),
        (SIN_INICIO, True),
        (AvisoDestino(1, "ALERTA", "Siempre", None, None), True),
        (AvisoDestino(2, "ALERTA", "Empieza hoy", HOY, HOY), True),        # bordes incluidos
        (AvisoDestino(3, "ALERTA", "Terminó ayer", None, date(2026, 11, 28)), False),
        (AvisoDestino(4, "ALERTA", "Empieza mañana", date(2026, 11, 30), None), False),
    ],
)
def test_vigencia_de_un_aviso(aviso, esperado) -> None:
    assert aviso.vigente_en(HOY) is esperado


def test_avisos_vigentes_se_ordenan_por_inicio() -> None:
    destino = Destino(15, "Demo", 63690, avisos=(SIN_FIN, VENCIDO, VIGENTE, SIN_INICIO))
    assert [a.id_aviso for a in destino.avisos_vigentes(HOY)] == [5, 7, 9]


# ── Caso de uso ─────────────────────────────────────────────────────────


def test_destino_con_avisos_vigentes(caso) -> None:
    respuesta = caso.ejecutar("15")

    assert respuesta.success is True
    assert respuesta.mensaje == "Consulta de avisos del destino exitosa"
    data = respuesta.data
    assert (data.id_destino, data.estado_destino, data.total_avisos) == (15, "RESTRINGIDO", 1)
    aviso = data.avisos[0]
    assert (aviso.id_aviso, aviso.tipo) == (7, "RESTRICCION")
    assert aviso.mensaje == "Acceso limitado a 50 personas por día en el sendero principal."
    assert (aviso.vigente_desde, aviso.vigente_hasta) == ("2026-10-01", "2026-12-31")


def test_sin_avisos_vigentes_devuelve_igual_el_estado(caso) -> None:
    respuesta = caso.ejecutar(17)

    assert respuesta.success is False
    assert respuesta.mensaje == "El destino no tiene avisos vigentes"
    assert (respuesta.data.estado_destino, respuesta.data.total_avisos, respuesta.data.avisos) == ("ABIERTO", 0, [])


def test_destino_cerrado_sin_avisos(caso) -> None:
    respuesta = caso.ejecutar(18)
    assert (respuesta.success, respuesta.data.estado_destino) == (False, "CERRADO")


def test_aviso_sin_fechas_se_muestra_con_null(destinos) -> None:
    destinos.crear_si_no_existe(Destino(19, "Obras", 63690, avisos=(SIN_FIN,)))
    aviso = ConsultarAvisosDestinoUseCase(destinos, hoy=lambda: HOY).ejecutar(19).data.avisos[0]
    assert (aviso.vigente_desde, aviso.vigente_hasta) == ("2026-11-01", None)


def test_la_vigencia_se_evalua_con_la_fecha_de_hoy(destinos) -> None:
    caso = ConsultarAvisosDestinoUseCase(destinos, hoy=lambda: date(2027, 4, 15))
    assert [a.id_aviso for a in caso.ejecutar(15).data.avisos] == [8]


@pytest.mark.parametrize("id_destino", [9999, 16])
def test_destino_inexistente_o_inactivo(caso, id_destino) -> None:
    with pytest.raises(DestinoActivoNoEncontradoError, match="^No existe un destino activo con el identificador indicado$"):
        caso.ejecutar(id_destino)


@pytest.mark.parametrize("id_destino", ["abc", "0", "-3", "", True])
def test_identificador_invalido(caso, id_destino) -> None:
    with pytest.raises(IdentificadorDestinoInvalidoError, match="^El identificador del destino no es válido$"):
        caso.ejecutar(id_destino)


def test_falla_de_base_de_datos(destinos) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    destinos.obtener_por_id = caer

    with pytest.raises(PersistenciaAvisosDestinoError, match="^No fue posible consultar los avisos del destino$"):
        ConsultarAvisosDestinoUseCase(destinos, hoy=lambda: HOY).ejecutar(15)


def test_datos_de_demostracion() -> None:
    destinos = InMemoryDestinoRepository()
    CargarDestinosGeograficosUseCase(destinos, InMemoryTerritorioRepository()).ejecutar()
    caso = ConsultarAvisosDestinoUseCase(destinos, hoy=lambda: HOY)

    con_avisos = caso.ejecutar(15)
    assert (con_avisos.data.estado_destino, [a.id_aviso for a in con_avisos.data.avisos]) == ("RESTRINGIDO", [7])
    sin_avisos = caso.ejecutar(20)
    assert (sin_avisos.success, sin_avisos.data.estado_destino) == (False, "ABIERTO")


def test_hoy_en_colombia_devuelve_una_fecha() -> None:
    assert isinstance(hoy_en_colombia(), date)
