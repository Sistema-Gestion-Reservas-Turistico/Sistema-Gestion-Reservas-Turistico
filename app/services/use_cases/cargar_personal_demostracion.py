"""Personal operativo de demostración para NEW-04: registra como personal a
los usuarios de prueba que ya existían (creados en cargar_rutas_transporte).

- 1: conductor.demo@correo.com (CONDUCTOR).
- 2: conductor.otro@correo.com (CONDUCTOR).
- 3: guia.demo@correo.com (GUIA): acompaña el tour del paquete 301 (HU-37),
  así que desactivarlo responde 409 por asignaciones futuras.

Es idempotente.
"""

from app.domain.entities.personal_operativo import (
    ROL_PERSONAL_CONDUCTOR,
    ROL_PERSONAL_GUIA,
    PersonalOperativo,
)
from app.domain.interfaces.personal_operativo import PersonalOperativoRepository
from app.domain.interfaces.usuarios import UsuarioRepository
from app.services.use_cases.cargar_rutas_transporte import (
    CORREO_CONDUCTOR_DEMO,
    CORREO_CONDUCTOR_OTRO,
    CORREO_GUIA_DEMO,
)


class CargarPersonalDemostracion:
    def __init__(self, usuarios: UsuarioRepository, personal: PersonalOperativoRepository) -> None:
        self._usuarios = usuarios
        self._personal = personal

    def ejecutar(self) -> None:
        for correo, rol, licencia in (
            (CORREO_CONDUCTOR_DEMO, ROL_PERSONAL_CONDUCTOR, "C2-DEMO-01"),
            (CORREO_CONDUCTOR_OTRO, ROL_PERSONAL_CONDUCTOR, "C2-DEMO-02"),
            (CORREO_GUIA_DEMO, ROL_PERSONAL_GUIA, None),
        ):
            usuario = self._usuarios.buscar_por_correo(correo)
            if usuario is None or self._personal.obtener_por_usuario(usuario.id) is not None:
                continue
            nombre = f"{usuario.nombres} {usuario.apellidos}".strip()
            self._personal.registrar(PersonalOperativo(0, usuario.id, nombre, rol, licencia))
