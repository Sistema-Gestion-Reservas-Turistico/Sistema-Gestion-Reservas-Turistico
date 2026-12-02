from dataclasses import replace

import pytest

from app.domain.entities.alimentacion import ItemMenu, Restaurante
from app.domain.exceptions.item_carta import (
    ComponentesComboInvalidosError,
    DatosItemCartaInvalidosError,
    ItemCartaDuplicadoError,
    PersistenciaItemCartaError,
    RestauranteAliadoNoEncontradoError,
)
from app.domain.models.item_carta import RegistrarItemCartaCreate
from app.domain.models.parametros_alojamiento_alimentacion import RESTRICCION_ALIMENTARIA
from app.repositories.adapters.in_memory_restaurante_repository import InMemoryRestauranteRepository
from app.services.use_cases.registrar_item_carta import RegistrarItemCartaUseCase, codigo_alergeno


class Valor:
    def __init__(self, codigo: str, activo: bool = True) -> None:
        self.codigo, self.nombre, self.activo = codigo, codigo.title(), activo


class ValoresSimulados:
    def listar(self, categoria):
        assert categoria == RESTRICCION_ALIMENTARIA
        return [Valor("VEGETARIANA"), Valor("VEGANA"), Valor("SIN_GLUTEN", activo=False)]


BASE = RegistrarItemCartaCreate(
    id_restaurante=12, tipo_item="PLATILLO", nombre="Bandeja paisa", precio=32000,
    contiene_alergenos=True, alergenos=["LACTEOS"],
)


class Entorno:
    """Restaurante 12 activo con dos ítems (1001 y 1002); el 13 inactivo; el 14 tiene el 1401."""

    def __init__(self) -> None:
        self.restaurantes = InMemoryRestauranteRepository()
        self.restaurantes.crear_si_no_existe(Restaurante(12, "Central", menu=(
            ItemMenu("Arepa", "DESAYUNO", id_item=1001, precio=5000, orden=1),
            ItemMenu("Limonada", "BEBIDA", id_item=1002, precio=6000, tipo_item="BEBIDA", orden=2),
        )))
        self.restaurantes.crear_si_no_existe(Restaurante(13, "Cerrado", estado="INACTIVO"))
        self.restaurantes.crear_si_no_existe(Restaurante(14, "Otro", menu=(ItemMenu("Sopa", "ALMUERZO", id_item=1401),)))
        self.valores = ValoresSimulados()

    def registrar(self, **cambios):
        return RegistrarItemCartaUseCase(self.restaurantes, self.valores).ejecutar(replace(BASE, **cambios))

    def carta(self, id_restaurante=12) -> list[tuple[int, str, int]]:
        menu = self.restaurantes.obtener_por_id(id_restaurante).menu
        return sorted((i.orden, i.nombre, i.id_item) for i in menu)


@pytest.fixture
def entorno() -> Entorno:
    return Entorno()


def invalido(entorno, mensaje: str, **cambios) -> None:
    with pytest.raises(DatosItemCartaInvalidosError) as error:
        entorno.registrar(**cambios)
    assert str(error.value) == mensaje


# ── Registro exitoso ────────────────────────────────────────────────────


def test_registra_platillo_disponible_al_final_de_la_carta(entorno) -> None:
    respuesta = entorno.registrar()
    data = respuesta.data

    assert respuesta.mensaje == "Ítem de carta registrado exitosamente"
    assert (data.id_item, data.id_restaurante, data.tipo_item, data.nombre, data.precio) == (
        1402, 12, "PLATILLO", "Bandeja paisa", 32000,
    )
    assert (data.contiene_alergenos, data.alergenos, data.etiquetas_dieta, data.orden, data.estado) == (
        True, ["LACTEOS"], [], 3, "DISPONIBLE",
    )


def test_id_unico_entre_restaurantes(entorno) -> None:
    assert entorno.registrar().data.id_item == 1402
    assert entorno.registrar(nombre="Sancocho").data.id_item == 1403


def test_orden_indicado_desplaza_los_siguientes(entorno) -> None:
    assert entorno.registrar(orden=1).data.orden == 1
    assert entorno.carta() == [(1, "Bandeja paisa", 1402), (2, "Arepa", 1001), (3, "Limonada", 1002)]


def test_orden_mayor_al_tamano_queda_de_ultimo(entorno) -> None:
    assert entorno.registrar(orden=40).data.orden == 3


def test_precio_decimal_y_campos_opcionales_se_guardan(entorno) -> None:
    data = entorno.registrar(
        precio=18500.5, descripcion="  Plato   típico ", ingredientes=["Frijoles", " frijoles ", "Arroz", ""],
        ingredientes_adicionales=["Aguacate"], imagen_url="https://img.example.com/bandeja.jpg",
        etiquetas_dieta=["vegetariana", "VEGETARIANA"],
    ).data
    guardado = next(i for i in entorno.restaurantes.obtener_por_id(12).menu if i.id_item == data.id_item)

    assert (data.precio, data.etiquetas_dieta) == (18500.5, ["VEGETARIANA"])
    assert (guardado.descripcion, guardado.ingredientes, guardado.ingredientes_adicionales) == (
        "Plato típico", ("Frijoles", "Arroz"), ("Aguacate",),
    )
    assert guardado.imagen_url == "https://img.example.com/bandeja.jpg"


def test_alergenos_se_guardan_como_codigos(entorno) -> None:
    data = entorno.registrar(alergenos=["lácteos", "Maní", "frutos secos", "LACTEOS"]).data
    assert data.alergenos == ["LACTEOS", "MANI", "FRUTOS_SECOS"]
    assert codigo_alergeno(" mariscos ") == "MARISCOS"


def test_sin_alergenos(entorno) -> None:
    data = entorno.registrar(contiene_alergenos=False, alergenos=[]).data
    assert (data.contiene_alergenos, data.alergenos) == (False, [])


def test_bebida_y_tipo_en_minusculas(entorno) -> None:
    assert entorno.registrar(tipo_item="bebida", nombre="Jugo de mora").data.tipo_item == "BEBIDA"


def test_combo_con_dos_items_del_restaurante(entorno) -> None:
    data = entorno.registrar(tipo_item="COMBO", nombre="Combo desayuno", componentes=[1001, 1002])
    guardado = entorno.restaurantes.obtener_por_id(12).menu[-1]
    assert (data.data.tipo_item, guardado.componentes) == ("COMBO", (1001, 1002))


def test_mismo_nombre_con_otro_tipo_si_se_permite(entorno) -> None:
    entorno.registrar(tipo_item="BEBIDA", nombre="Arepa", contiene_alergenos=False, alergenos=None)


def test_mismo_nombre_en_otro_restaurante_si_se_permite(entorno) -> None:
    entorno.registrar(id_restaurante=14, nombre="Arepa")


# ── Duplicado, restaurante y combos ─────────────────────────────────────


@pytest.mark.parametrize("nombre", ["Arepa", "  arepa ", "AREPA"])
def test_duplicado_por_nombre_y_tipo(entorno, nombre) -> None:
    with pytest.raises(ItemCartaDuplicadoError, match="Ya existe un ítem con el mismo nombre y tipo en el restaurante"):
        entorno.registrar(nombre=nombre)


@pytest.mark.parametrize("id_restaurante", [9999, 13])
def test_restaurante_inexistente_o_inactivo(entorno, id_restaurante) -> None:
    with pytest.raises(RestauranteAliadoNoEncontradoError, match="No existe un restaurante aliado activo con el identificador indicado"):
        entorno.registrar(id_restaurante=id_restaurante)


@pytest.mark.parametrize("componentes", [None, [], [1001], [1001, 1001]])
def test_combo_con_menos_de_dos_componentes(entorno, componentes) -> None:
    invalido(
        entorno, "Un combo debe incluir al menos dos ítems existentes del restaurante en componentes",
        tipo_item="COMBO", nombre="Combo", componentes=componentes,
    )


def test_combo_con_items_de_otro_restaurante(entorno) -> None:
    with pytest.raises(ComponentesComboInvalidosError, match="no existen: 1401, 9999"):
        entorno.registrar(tipo_item="COMBO", nombre="Combo", componentes=[1001, 1401, 9999])
    assert len(entorno.restaurantes.obtener_por_id(12).menu) == 2


def test_solo_un_combo_lleva_componentes(entorno) -> None:
    invalido(entorno, "Solo un ítem de tipo COMBO puede tener componentes", componentes=[1001, 1002])


# ── Validaciones de campos (400) ────────────────────────────────────────


def test_sin_contiene_alergenos(entorno) -> None:
    invalido(entorno, "Debe indicar si el ítem contiene alérgenos comunes", contiene_alergenos=None)


@pytest.mark.parametrize("alergenos", [None, [], ["  "]])
def test_contiene_alergenos_sin_lista(entorno, alergenos) -> None:
    invalido(entorno, "Si el ítem contiene alérgenos debe indicar al menos uno en alergenos", alergenos=alergenos)


def test_no_contiene_alergenos_pero_los_lista(entorno) -> None:
    invalido(
        entorno, "Si el ítem no contiene alérgenos, la lista alergenos debe estar vacía",
        contiene_alergenos=False, alergenos=["MANI"],
    )


@pytest.mark.parametrize("precio", [0, -1, -0.5])
def test_precio_mayor_a_cero(entorno, precio) -> None:
    invalido(entorno, "El precio debe ser mayor a 0", precio=precio)


@pytest.mark.parametrize(
    ("cambios", "mensaje"),
    [
        ({"id_restaurante": None}, "Debe indicar el restaurante"),
        ({"id_restaurante": 0}, "El identificador del restaurante debe ser un entero positivo"),
        ({"tipo_item": None}, "Debe indicar el tipo de ítem"),
        ({"tipo_item": "POSTRE"}, "El tipo de ítem debe ser PLATILLO, BEBIDA o COMBO"),
        ({"nombre": "   "}, "Debe indicar el nombre del ítem"),
        ({"nombre": "x" * 101}, "El nombre del ítem no puede superar 100 caracteres"),
        ({"descripcion": "x" * 501}, "La descripción no puede superar 500 caracteres"),
        ({"precio": None}, "Debe indicar el precio"),
        ({"precio": True}, "El precio debe ser mayor a 0"),
        ({"orden": 0}, "El orden debe ser un entero mayor a 0"),
        ({"imagen_url": "bandeja.jpg"}, "La URL de la imagen debe comenzar con http:// o https://"),
        ({"etiquetas_dieta": ["KETO"]}, "La etiqueta de dieta KETO no existe en el catálogo de parámetros"),
        ({"etiquetas_dieta": ["SIN_GLUTEN"]}, "La etiqueta de dieta SIN_GLUTEN no existe en el catálogo de parámetros"),
    ],
)
def test_campos_invalidos(entorno, cambios, mensaje) -> None:
    invalido(entorno, mensaje, **cambios)


def test_validaciones_no_guardan_nada(entorno) -> None:
    with pytest.raises(DatosItemCartaInvalidosError):
        entorno.registrar(contiene_alergenos=None)
    assert len(entorno.restaurantes.obtener_por_id(12).menu) == 2


# ── Falla de base de datos ──────────────────────────────────────────────


def test_falla_al_guardar(entorno) -> None:
    class Caido(InMemoryRestauranteRepository):
        def agregar_item(self, id_restaurante, item):
            raise ConnectionError("BD no disponible")

    entorno.restaurantes = Caido()
    with pytest.raises(PersistenciaItemCartaError, match="No fue posible registrar el ítem en la carta"):
        entorno.registrar()


def test_falla_al_leer_el_catalogo_de_etiquetas(entorno) -> None:
    class Caido:
        def listar(self, categoria):
            raise ConnectionError("BD no disponible")

    entorno.valores = Caido()
    with pytest.raises(PersistenciaItemCartaError):
        entorno.registrar(etiquetas_dieta=["VEGETARIANA"])
