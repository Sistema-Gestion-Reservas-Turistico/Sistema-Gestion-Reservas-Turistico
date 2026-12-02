"""HU-44 / TEC-08: pasa los menús especiales a VIGENTE al llegar su
fecha_inicio y a VENCIDO al pasar su fecha_fin, sin intervención manual."""

from collections.abc import Callable
from datetime import date

from app.domain.interfaces.menu_especial import MenuEspecialRepository
from app.services.use_cases.consultar_avisos_destino import hoy_en_colombia


class ActualizarEstadoMenusEspecialesUseCase:
    def __init__(
        self, menus: MenuEspecialRepository, hoy: Callable[[], date] = hoy_en_colombia
    ) -> None:
        self._menus = menus
        self._hoy = hoy

    def ejecutar(self) -> dict[str, int]:
        """Devuelve cuántos menús cambiaron a cada estado."""
        return self._menus.actualizar_estados(self._hoy())
