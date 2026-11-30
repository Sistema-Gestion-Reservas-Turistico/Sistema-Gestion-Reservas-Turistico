import re
from dataclasses import replace
from datetime import date

import pytest

from app.domain.entities.destino import AvisoDestino, Destino
from app.domain.entities.municipio import MunicipioTerritorial
from app.domain.exceptions.alojamiento import MunicipioHabilitadoNoEncontradoError
from app.domain.exceptions.destino import DestinoNoEncontradoError
from app.domain.exceptions.ficha_destino import IdentificadorDestinoInvalidoError
from app.domain.exceptions.gestion_destino import (
    DatosDestinoInvalidosError,
    DestinoDuplicadoError,
    PersistenciaDestinoError,
)
from app.domain.models.destino import AvisoDestinoCreate, DestinoCreate
from app.repositories.adapters.in_memory_categorias_parametros_repository import (
    InMemoryCategoriaParametroRepository,
)
from app.repositories.adapters.in_memory_destino_repository import (
    InMemoryDestinoRepository,
)
from app.repositories.adapters.in_memory_territorio_repository import (
    InMemoryTerritorioRepository,
)
from app.repositories.adapters.in_memory_valores_categorias_repository import (
    InMemoryValoresCategoriaRepository,
)
from app.services.use_cases.cargar_parametros_paquetes import CargarParametrosPaquetes
from app.services.use_cases.gestionar_destino import (
    ActualizarDestinoUseCase,
    RegistrarDestinoUseCase,
)


def datos(**cambios) -> DestinoCreate:
    base = DestinoCreate(
        nombre="Reserva Natural Demo",
        descripcion="Senderos y miradores",
        id_municipio=63690,
        tipos_turismo=["AVENTURA", "ECOTURISMO"],
        actividades=["Senderismo", "Observación de aves"],
        imagen_principal_url="https://almacenamiento.ejemplo.com/destinos/15.jpg",
    )
    return replace(base, **cambios)


@pytest.fixture
def territorios() -> InMemoryTerritorioRepository:
    repo = InMemoryTerritorioRepository()
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63690, 4.55, 4.72, -75.66, -75.46, "Salento", 63)
    )
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63001, 4.50, 4.57, -75.72, -75.64, "Armenia", 63)
    )
    repo.crear_municipio_si_no_existe(
        MunicipioTerritorial(63130, 4.48, 4.57, -75.72, -75.60, "Calarcá", 63, habilitado=False)
    )
    return repo


@pytest.fixture
def valores() -> InMemoryValoresCategoriaRepository:
    """TIPO_TURISMO con AVENTURA, ECOTURISMO, CULTURAL y GASTRONOMICO."""
    categorias = InMemoryCategoriaParametroRepository()
    repo = InMemoryValoresCategoriaRepository()
    CargarParametrosPaquetes(categorias, repo).ejecutar()
    return repo


@pytest.fixture
def destinos() -> InMemoryDestinoRepository:
    return InMemoryDestinoRepository()


@pytest.fixture
def registrar(destinos, territorios, valores) -> RegistrarDestinoUseCase:
    return RegistrarDestinoUseCase(destinos, territorios, valores)


@pytest.fixture
def actualizar(destinos, territorios, valores) -> ActualizarDestinoUseCase:
    return ActualizarDestinoUseCase(destinos, territorios, valores)


def exacto(mensaje: str) -> str:
    return f"^{re.escape(mensaje)}$"


# ── Registro ────────────────────────────────────────────────────────────


def test_registra_destino_activo_con_coordenadas_pendientes(registrar, destinos) -> None:
    respuesta = registrar.ejecutar(datos())

    assert respuesta.mensaje == "Destino registrado exitosamente"
    data = respuesta.data
    assert (data.id_destino, data.nombre, data.id_municipio) == (1, "Reserva Natural Demo", 63690)
    assert data.tipos_turismo == ["AVENTURA", "ECOTURISMO"]
    assert (data.estado_destino, data.estado_coordenadas, data.estado) == (
        "ABIERTO", "PENDIENTES", "ACTIVO",
    )
    guardado = destinos.obtener_por_id(1)
    assert [(a.id, a.nombre) for a in guardado.actividades] == [
        (1, "Senderismo"), (2, "Observación de aves"),
    ]
    assert guardado.descripcion == "Senderos y miradores"
    assert (guardado.latitud, guardado.longitud) == (None, None)


def test_normaliza_tipos_de_turismo_y_quita_repetidos(registrar) -> None:
    data = registrar.ejecutar(datos(tipos_turismo=["aventura", " Ecoturismo ", "AVENTURA"])).data
    assert data.tipos_turismo == ["AVENTURA", "ECOTURISMO"]


def test_el_id_no_pisa_destinos_sembrados(registrar, destinos) -> None:
    destinos.crear_si_no_existe(Destino(15, "Sembrado", 63690))
    destinos.crear_si_no_existe(Destino(20, "Otro sembrado", 63690))
    assert registrar.ejecutar(datos()).data.id_destino == 21


def test_registra_avisos_con_id_unico(registrar, destinos) -> None:
    destinos.crear_si_no_existe(
        Destino(15, "Sembrado", 63690, avisos=(AvisoDestino(8, "ALERTA", "x"),))
    )
    avisos = [
        AvisoDestinoCreate("restriccion", "Cupo limitado", "2026-10-01", "2026-12-31"),
        AvisoDestinoCreate("ALERTA", "Vía en obras"),
    ]
    creado = destinos.obtener_por_id(registrar.ejecutar(datos(avisos=avisos)).data.id_destino)

    assert creado.avisos == (
        AvisoDestino(9, "RESTRICCION", "Cupo limitado", date(2026, 10, 1), date(2026, 12, 31)),
        AvisoDestino(10, "ALERTA", "Vía en obras", None, None),
    )


@pytest.mark.parametrize("estado", ["ABIERTO", "restringido", "CERRADO"])
def test_estado_destino_valido(registrar, estado) -> None:
    assert registrar.ejecutar(datos(estado_destino=estado)).data.estado_destino == estado.upper()


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"tipos_turismo": []}, "Debe indicar al menos un tipo de turismo"),
        ({"tipos_turismo": None}, "Debe indicar al menos un tipo de turismo"),
        ({"tipos_turismo": [" "]}, "Cada tipo de turismo debe ser un código de texto no vacío"),
        ({"nombre": None}, "El nombre del destino es obligatorio"),
        ({"nombre": "   "}, "El nombre del destino es obligatorio"),
        ({"id_municipio": None}, "El identificador del municipio es obligatorio"),
        ({"id_municipio": 0}, "El identificador del municipio debe ser un entero positivo"),
        ({"actividades": [""]}, "Cada actividad debe ser un nombre de texto no vacío"),
        ({"imagen_principal_url": "ftp://x/y.jpg"}, "La imagen principal debe ser una URL http o https válida"),
        ({"estado_destino": "PELIGROSO"}, "El estado del destino debe ser ABIERTO, RESTRINGIDO o CERRADO"),
        ({"avisos": [AvisoDestinoCreate(None, "x")]}, "Cada aviso debe indicar el tipo"),
        ({"avisos": [AvisoDestinoCreate("ALERTA", " ")]}, "Cada aviso debe indicar el mensaje"),
        (
            {"avisos": [AvisoDestinoCreate("ALERTA", "x", "01/10/2026")]},
            "La fecha vigente_desde del aviso debe tener el formato YYYY-MM-DD",
        ),
        (
            {"avisos": [AvisoDestinoCreate("ALERTA", "x", "2026-12-31", "2026-10-01")]},
            "La fecha vigente_hasta del aviso no puede ser anterior a vigente_desde",
        ),
        (
            {"tipos_turismo": ["AVENTURA", "PLAYA"]},
            "El tipo de turismo PLAYA no es un valor activo de la categoría TIPO_TURISMO",
        ),
    ],
)
def test_datos_invalidos(registrar, cambios, mensaje) -> None:
    with pytest.raises(DatosDestinoInvalidosError, match=exacto(mensaje)):
        registrar.ejecutar(datos(**cambios))


def test_aviso_de_un_solo_dia_es_valido(registrar) -> None:
    aviso = AvisoDestinoCreate("ALERTA", "Evento", "2026-12-24", "2026-12-24")
    assert registrar.ejecutar(datos(avisos=[aviso])).success is True


def test_tipo_de_turismo_inactivo_se_rechaza(registrar, valores) -> None:
    cultural = next(v for v in valores.listar("TIPO_TURISMO") if v.codigo == "CULTURAL")
    valores.actualizar_estado("TIPO_TURISMO", cultural.id, False)
    with pytest.raises(DatosDestinoInvalidosError, match="CULTURAL no es un valor activo"):
        registrar.ejecutar(datos(tipos_turismo=["CULTURAL"]))


@pytest.mark.parametrize("id_municipio", [99999, 63130])
def test_municipio_inexistente_o_deshabilitado(registrar, id_municipio) -> None:
    with pytest.raises(MunicipioHabilitadoNoEncontradoError):
        registrar.ejecutar(datos(id_municipio=id_municipio))


def test_destino_duplicado_en_el_municipio(registrar) -> None:
    registrar.ejecutar(datos())
    with pytest.raises(
        DestinoDuplicadoError, match=exacto("Ya existe un destino con el mismo nombre en el municipio")
    ):
        registrar.ejecutar(datos(nombre="  reserva   NATURAL demo "))


def test_mismo_nombre_en_otro_municipio_si_se_permite(registrar) -> None:
    registrar.ejecutar(datos())
    assert registrar.ejecutar(datos(id_municipio=63001)).data.id_destino == 2


def test_falla_de_base_de_datos_al_registrar(registrar, destinos) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    destinos.crear = caer

    with pytest.raises(PersistenciaDestinoError, match=exacto("No fue posible registrar el destino")):
        registrar.ejecutar(datos())


def test_falla_al_consultar_parametros_al_registrar(registrar, valores) -> None:
    def caer(*_):
        raise ConnectionError("BD no disponible")
    valores.listar_activos = caer

    with pytest.raises(PersistenciaDestinoError, match=exacto("No fue posible registrar el destino")):
        registrar.ejecutar(datos())


# ── Edición ─────────────────────────────────────────────────────────────


def test_edita_conservando_id_estado_y_coordenadas(registrar, actualizar, destinos) -> None:
    id_destino = registrar.ejecutar(datos()).data.id_destino
    destinos.actualizar_coordenadas(id_destino, 4.63, -75.57)

    respuesta = actualizar.ejecutar(
        str(id_destino), datos(nombre="Reserva Renovada", estado_destino="CERRADO")
    )

    assert respuesta.mensaje == "Destino actualizado exitosamente"
    assert (respuesta.data.id_destino, respuesta.data.nombre) == (id_destino, "Reserva Renovada")
    assert (respuesta.data.estado_destino, respuesta.data.estado) == ("CERRADO", "ACTIVO")
    assert respuesta.data.estado_coordenadas == "REGISTRADAS"
    guardado = destinos.obtener_por_id(id_destino)
    assert (guardado.latitud, guardado.longitud) == (4.63, -75.57)


def test_cambiar_de_municipio_reinicia_las_coordenadas(registrar, actualizar, destinos) -> None:
    id_destino = registrar.ejecutar(datos()).data.id_destino
    destinos.actualizar_coordenadas(id_destino, 4.63, -75.57)

    data = actualizar.ejecutar(id_destino, datos(id_municipio=63001)).data

    assert data.estado_coordenadas == "PENDIENTES"
    assert destinos.obtener_por_id(id_destino).latitud is None


def test_editar_un_destino_inactivo_lo_deja_inactivo(actualizar, destinos) -> None:
    destinos.crear_si_no_existe(Destino(16, "Inactivo", 63690, activo=False))
    assert actualizar.ejecutar(16, datos()).data.estado == "INACTIVO"


def test_los_avisos_enviados_reemplazan_a_los_anteriores(actualizar, destinos) -> None:
    destinos.crear_si_no_existe(Destino(15, "Demo", 63690, avisos=(AvisoDestino(7, "ALERTA", "Viejo"),)))
    actualizar.ejecutar(15, datos(avisos=[AvisoDestinoCreate("ALERTA", "Nuevo")]))
    assert [(a.id_aviso, a.mensaje) for a in destinos.obtener_por_id(15).avisos] == [(8, "Nuevo")]


def test_editar_sin_cambiar_el_nombre_no_es_duplicado(registrar, actualizar) -> None:
    id_destino = registrar.ejecutar(datos()).data.id_destino
    assert actualizar.ejecutar(id_destino, datos(descripcion="Nueva")).success is True


def test_editar_al_nombre_de_otro_destino_es_duplicado(registrar, actualizar) -> None:
    registrar.ejecutar(datos())
    otro = registrar.ejecutar(datos(nombre="Mirador")).data.id_destino
    with pytest.raises(DestinoDuplicadoError):
        actualizar.ejecutar(otro, datos())


@pytest.mark.parametrize("id_destino", ["abc", "0", "-1", True])
def test_editar_con_identificador_invalido(actualizar, id_destino) -> None:
    with pytest.raises(IdentificadorDestinoInvalidoError):
        actualizar.ejecutar(id_destino, datos())


def test_editar_destino_inexistente(actualizar) -> None:
    with pytest.raises(DestinoNoEncontradoError, match=exacto("No existe un destino con el identificador indicado")):
        actualizar.ejecutar(9999, datos())


def test_editar_aplica_las_mismas_validaciones(registrar, actualizar) -> None:
    id_destino = registrar.ejecutar(datos()).data.id_destino
    with pytest.raises(DatosDestinoInvalidosError, match="Debe indicar al menos un tipo de turismo"):
        actualizar.ejecutar(id_destino, datos(tipos_turismo=[]))
    with pytest.raises(MunicipioHabilitadoNoEncontradoError):
        actualizar.ejecutar(id_destino, datos(id_municipio=63130))


@pytest.mark.parametrize("metodo", ["obtener_por_id", "actualizar"])
def test_falla_de_base_de_datos_al_editar(registrar, actualizar, destinos, metodo) -> None:
    id_destino = registrar.ejecutar(datos()).data.id_destino

    def caer(*_):
        raise ConnectionError("BD no disponible")
    setattr(destinos, metodo, caer)

    with pytest.raises(PersistenciaDestinoError, match=exacto("No fue posible actualizar el destino")):
        actualizar.ejecutar(id_destino, datos())
