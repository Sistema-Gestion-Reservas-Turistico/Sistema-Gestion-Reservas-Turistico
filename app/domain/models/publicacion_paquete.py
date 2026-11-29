from dataclasses import dataclass

from app.domain.entities.costeo_paquete import CosteoPaquete


MENSAJE_PAQUETE_PUBLICADO = "Paquete publicado exitosamente"


@dataclass(frozen=True)
class PublicacionPaqueteResponse:
    mensaje: str
    id_paquete: int
    estado: str
    costeo: CosteoPaquete
    success: bool = True
