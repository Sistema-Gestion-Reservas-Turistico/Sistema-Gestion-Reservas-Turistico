"""Paquetes de demostración para HU-51 mientras no exista la publicación (HU-50).

Sin HU-50 ningún paquete llega a PUBLICADO y el catálogo estaría siempre
vacío. Se usan ids desde 301 y nombres distintos a los de los ejemplos de
HU-46 para no chocar con los paquetes que cree el administrador.
Es idempotente.
"""

from datetime import date

from app.domain.entities.paquete_turistico import (
    ESTADO_BORRADOR,
    ESTADO_PUBLICADO,
    PaqueteTuristico,
    Recomendacion,
)
from app.domain.interfaces.paquete_turistico import PaqueteTuristicoRepository


_PAQUETES = (
    PaqueteTuristico(
        id_paquete=301,
        nombre="Aventura en el Valle de Cocora",
        descripcion="Caminata por el valle de las palmas de cera y avistamiento de aves",
        id_destino=15,
        categoria="AVENTURA",
        nivel_exigencia="MEDIO",
        fecha_inicio=date(2027, 4, 9),
        fecha_fin=date(2027, 4, 12),
        cupo_maximo=20,
        condiciones="Edad mínima 12 años",
        estado=ESTADO_PUBLICADO,
        precio=2450000,
        # HU-53: el 302 queda sin recomendaciones a propósito.
        recomendaciones=(
            Recomendacion("ROPA", "Chaqueta impermeable"),
            Recomendacion("CALZADO", "Botas de senderismo"),
            Recomendacion("EQUIPO", "Linterna frontal"),
        ),
    ),
    PaqueteTuristico(
        id_paquete=302,
        nombre="Sabores del Quindío",
        descripcion="Recorrido por fincas cafeteras y cocina tradicional",
        id_destino=15,
        categoria="GASTRONOMICO",
        nivel_exigencia="BAJO",
        fecha_inicio=date(2027, 5, 14),
        fecha_fin=date(2027, 5, 16),
        cupo_maximo=15,
        condiciones="",
        estado=ESTADO_PUBLICADO,
        precio=1180000,
    ),
    PaqueteTuristico(
        id_paquete=303,
        nombre="Expedición al Nevado del Tolima",
        descripcion="Ascenso de alta montaña (aún en preparación)",
        id_destino=15,
        categoria="AVENTURA",
        nivel_exigencia="ALTO",
        fecha_inicio=date(2027, 6, 1),
        fecha_fin=date(2027, 6, 5),
        cupo_maximo=10,
        condiciones="Experiencia previa en montaña",
        estado=ESTADO_BORRADOR,  # no debe aparecer en el catálogo
    ),
)


class CargarPaquetesDemostracion:
    def __init__(self, paquetes: PaqueteTuristicoRepository) -> None:
        self._paquetes = paquetes

    def ejecutar(self) -> None:
        for paquete in _PAQUETES:
            self._paquetes.crear_si_no_existe(paquete)
