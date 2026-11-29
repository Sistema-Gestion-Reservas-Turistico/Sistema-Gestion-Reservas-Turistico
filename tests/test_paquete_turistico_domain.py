from datetime import date

import pytest

from app.domain.entities.paquete_turistico import (
    ESTADO_BORRADOR,
    PaqueteTuristico,
    calcular_duracion_dias,
)
from app.domain.exceptions.paquete_turistico import PaqueteDuplicadoError
from app.repositories.adapters.in_memory_paquete_turistico_repository import (
    InMemoryPaqueteTuristicoRepository,
)


def paquete(nombre: str = "Aventura en el Eje Cafetero", **cambios) -> PaqueteTuristico:
    datos = {
        "id_paquete": 0,
        "nombre": nombre,
        "descripcion": "",
        "id_destino": 15,
        "categoria": "AVENTURA",
        "nivel_exigencia": "MEDIO",
        "fecha_inicio": date(2027, 2, 5),
        "fecha_fin": date(2027, 2, 8),
        "cupo_maximo": 30,
        "condiciones": "",
    }
    datos.update(cambios)
    return PaqueteTuristico(**datos)


@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        (date(2027, 2, 5), date(2027, 2, 8), 4),
        (date(2027, 2, 5), date(2027, 2, 5), 1),
        (date(2027, 2, 27), date(2027, 3, 2), 4),  # cruza fin de mes
        (date(2028, 2, 28), date(2028, 3, 1), 3),  # año bisiesto
    ],
)
def test_duracion_dias_incluye_inicio_y_fin(inicio, fin, esperado) -> None:
    assert calcular_duracion_dias(inicio, fin) == esperado
    assert paquete(fecha_inicio=inicio, fecha_fin=fin).duracion_dias == esperado


def test_paquete_nuevo_queda_en_borrador_y_no_es_visible() -> None:
    nuevo = paquete()
    assert nuevo.estado == ESTADO_BORRADOR
    assert nuevo.visible_para_clientes is False


def test_mismo_nombre_ignora_mayusculas_y_espacios() -> None:
    assert paquete("  aventura EN el eje cafetero ").tiene_mismo_nombre_y_fechas(paquete())
    assert not paquete().tiene_mismo_nombre_y_fechas(
        paquete(fecha_fin=date(2027, 2, 9))
    )


def test_repositorio_asigna_ids_y_rechaza_duplicados() -> None:
    repo = InMemoryPaqueteTuristicoRepository()
    primero = repo.crear(paquete())
    segundo = repo.crear(paquete(fecha_inicio=date(2027, 3, 1), fecha_fin=date(2027, 3, 4)))

    assert (primero.id_paquete, segundo.id_paquete) == (1, 2)
    assert repo.obtener_por_id(1) == primero
    with pytest.raises(PaqueteDuplicadoError):
        repo.crear(paquete("AVENTURA EN EL EJE CAFETERO"))
