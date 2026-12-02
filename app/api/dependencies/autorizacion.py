from collections.abc import Callable

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.dependencies.sesion import obtener_sesion_opcional
from app.domain.entities.sesion import SesionUsuario
from app.services.security.jwt_tokens import decodificar_token_jwt


def autorizar_administrador(
    request: Request,
    x_rol: str | None = Header(default=None, alias="X-Rol"),
    sesion: SesionUsuario | None = Depends(obtener_sesion_opcional),
) -> None:
    rol = sesion.rol if sesion is not None else getattr(request.state, "rol", None)
    if sesion is None and rol is None:
        rol = x_rol if x_rol is not None else "Administrador"
    if rol != "Administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tiene permisos para realizar esta acción",
        )


_bearer = HTTPBearer(auto_error=False)


def autenticar_jwt(
    credenciales: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> dict:
    if credenciales is None or credenciales.scheme.casefold() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required",
        )
    try:
        return decodificar_token_jwt(credenciales.credentials)
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required",
        ) from error


def autorizar_administrador_jwt(
    request: Request,
    claims: dict = Depends(autenticar_jwt),
) -> None:
    rol = claims["rol"]
    request.state.rol = rol
    if rol != "Administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tiene permisos para realizar esta acción",
        )


class AccesoDenegadoError(HTTPException):
    """403 cuyo mensaje propio (en español) se devuelve sin traducir."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=mensaje)


ROL_CONDUCTOR = "Conductor"
ROL_GUIA = "Guía"


def requerir_rol_jwt(rol_requerido: str, mensaje_403: str) -> Callable[..., int]:
    """API_INT_ValidarRol con el 403 propio de cada endpoint.

    La dependencia devuelta entrega el id del usuario autenticado.
    """

    def autorizar(request: Request, claims: dict = Depends(autenticar_jwt)) -> int:
        rol = claims["rol"]
        request.state.rol = rol
        if rol != rol_requerido:
            raise AccesoDenegadoError(mensaje_403)
        return int(claims["sub"])

    return autorizar


def requerir_conductor_jwt(mensaje_403: str) -> Callable[..., int]:
    return requerir_rol_jwt(ROL_CONDUCTOR, mensaje_403)


# HU-26: mapa de la ruta.
autorizar_conductor_jwt = requerir_conductor_jwt(
    "Solo un usuario con rol Conductor puede consultar el mapa de la ruta"
)

# HU-23: estado operativo del vehículo.
autorizar_conductor_vehiculo_jwt = requerir_conductor_jwt(
    "Solo un usuario con rol Conductor puede cambiar el estado del vehículo"
)

# HU-27: paradas de la ruta.
autorizar_guia_jwt = requerir_rol_jwt(
    ROL_GUIA, "Solo un usuario con rol Guía puede consultar las paradas de la ruta"
)
