from abc import ABC, abstractmethod

from app.domain.entities.restricciones_categoria import RestriccionesCategoria


class RestriccionesCategoriaRepository(ABC):
    """Restricciones por categoría de viaje (HU-55).

    Ninguna historia las registra todavía; hoy solo existen las de
    demostración.
    """

    @abstractmethod
    def obtener(self, categoria: str) -> RestriccionesCategoria | None:
        raise NotImplementedError

    @abstractmethod
    def guardar_si_no_existe(self, restricciones: RestriccionesCategoria) -> RestriccionesCategoria:
        raise NotImplementedError
