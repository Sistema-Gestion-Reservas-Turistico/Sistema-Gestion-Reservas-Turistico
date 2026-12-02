from abc import ABC, abstractmethod

from app.domain.entities.ajuste_alojamiento import AjusteAlojamiento


class AjusteAlojamientoRepository(ABC):
    @abstractmethod
    def registrar(self, ajuste: AjusteAlojamiento) -> AjusteAlojamiento:
        """Asigna el id y guarda la traza del ajuste."""
        raise NotImplementedError

    @abstractmethod
    def listar_por_paquete(self, id_paquete: int) -> list[AjusteAlojamiento]:
        raise NotImplementedError
