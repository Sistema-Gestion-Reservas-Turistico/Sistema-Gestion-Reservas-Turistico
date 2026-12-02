from abc import ABC, abstractmethod

from app.domain.entities.personal_operativo import PersonalOperativo


class PersonalOperativoRepository(ABC):
    @abstractmethod
    def registrar(self, personal: PersonalOperativo) -> PersonalOperativo:
        """Asigna el id y guarda."""
        raise NotImplementedError

    @abstractmethod
    def obtener(self, id_personal: int) -> PersonalOperativo | None:
        raise NotImplementedError

    @abstractmethod
    def obtener_por_usuario(self, id_usuario: int) -> PersonalOperativo | None:
        raise NotImplementedError

    @abstractmethod
    def actualizar_estado(self, id_personal: int, estado: str) -> PersonalOperativo:
        raise NotImplementedError
