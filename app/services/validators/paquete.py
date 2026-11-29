"""Validaciones comunes a los endpoints de componentes del paquete."""

from app.domain.exceptions.paquete_turistico import IdentificadorPaqueteInvalidoError


def validar_id_paquete(id_paquete: int | str) -> int:
    """Identificador de paquete de la URL: entero positivo ("abc" -> 400)."""
    if isinstance(id_paquete, bool):
        raise IdentificadorPaqueteInvalidoError()
    if isinstance(id_paquete, str):
        texto = id_paquete.strip()
        if not texto.isascii() or not texto.isdigit():
            raise IdentificadorPaqueteInvalidoError()
        id_paquete = int(texto)
    if not isinstance(id_paquete, int) or id_paquete <= 0:
        raise IdentificadorPaqueteInvalidoError()
    return id_paquete
