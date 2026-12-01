from threading import Lock

from app.domain.entities.restricciones_categoria import RestriccionesCategoria
from app.domain.interfaces.restricciones_categoria import RestriccionesCategoriaRepository


class InMemoryRestriccionesCategoriaRepository(RestriccionesCategoriaRepository):
    def __init__(self) -> None:
        self._por_categoria: dict[str, RestriccionesCategoria] = {}
        self._lock = Lock()

    def obtener(self, categoria: str) -> RestriccionesCategoria | None:
        with self._lock:
            return self._por_categoria.get(categoria.casefold())

    def guardar_si_no_existe(self, restricciones: RestriccionesCategoria) -> RestriccionesCategoria:
        with self._lock:
            return self._por_categoria.setdefault(restricciones.categoria.casefold(), restricciones)
