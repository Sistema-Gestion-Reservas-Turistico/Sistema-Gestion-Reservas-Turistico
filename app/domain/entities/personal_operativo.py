"""Personal operativo: conductores y guías (NEW-04).

Cada registro apunta a un ``Usuario`` con rol Conductor o Guía. El estado se
copia en el usuario, así HU-22 (que exige un conductor ACTIVO) deja de
ofrecer a quien está INACTIVO.
"""

from dataclasses import dataclass


ROL_PERSONAL_CONDUCTOR = "CONDUCTOR"
ROL_PERSONAL_GUIA = "GUIA"
ROLES_PERSONAL = (ROL_PERSONAL_CONDUCTOR, ROL_PERSONAL_GUIA)
# Código del personal -> rol del usuario (el que llevan los JWT).
ROL_USUARIO_POR_PERSONAL = {ROL_PERSONAL_CONDUCTOR: "Conductor", ROL_PERSONAL_GUIA: "Guía"}

ESTADO_PERSONAL_ACTIVO = "ACTIVO"
ESTADO_PERSONAL_INACTIVO = "INACTIVO"
ESTADOS_PERSONAL = (ESTADO_PERSONAL_ACTIVO, ESTADO_PERSONAL_INACTIVO)


@dataclass(frozen=True)
class PersonalOperativo:
    id_personal: int
    id_usuario: int
    nombre: str
    rol: str  # CONDUCTOR | GUIA
    licencia_conduccion: str | None = None  # obligatoria para conductores
    estado: str = ESTADO_PERSONAL_ACTIVO
