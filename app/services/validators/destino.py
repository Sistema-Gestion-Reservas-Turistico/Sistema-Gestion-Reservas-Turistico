"""Validaciones comunes a los endpoints que reciben un destino en la URL."""

from app.domain.exceptions.ficha_destino import IdentificadorDestinoInvalidoError


def validar_id_destino(id_destino: int | str) -> int:
    """Identificador de destino de la URL: entero positivo ("abc" -> 400)."""
    if isinstance(id_destino, bool) or not isinstance(id_destino, (int, str)):
        raise IdentificadorDestinoInvalidoError()
    try:
        id_validado = int(id_destino)
    except (TypeError, ValueError) as error:
        raise IdentificadorDestinoInvalidoError() from error
    if id_validado <= 0:
        raise IdentificadorDestinoInvalidoError()
    return id_validado
