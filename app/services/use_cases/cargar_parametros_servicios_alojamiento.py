from app.domain.models.servicios_alojamiento import SERVICIO_ALOJAMIENTO
from app.services.use_cases.sembrar_parametros import SembradorParametros


class CargarParametrosServiciosAlojamiento(SembradorParametros):
    """Siembra la categoría SERVICIO_ALOJAMIENTO (HU-34).

    Son los códigos que NEW-02 guarda en ``servicios`` y que HU-34 muestra
    con su nombre e ícono.
    """

    DEFINICIONES = (
        (
            SERVICIO_ALOJAMIENTO,
            "Servicio de alojamiento",
            "Comodidades que ofrecen los alojamientos",
            (
                ("WIFI", "Wi-Fi gratuito"),
                ("PISCINA", "Piscina"),
                ("DESAYUNO", "Desayuno incluido"),
                ("PARQUEADERO", "Parqueadero"),
                ("RESTAURANTE", "Restaurante"),
                ("GIMNASIO", "Gimnasio"),
                ("SPA", "Spa"),
                ("AIRE_ACONDICIONADO", "Aire acondicionado"),
            ),
        ),
    )
