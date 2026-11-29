"""Errores de HU-50. El id inválido y el paquete inexistente son los comunes
de ``app/domain/exceptions/paquete_turistico.py``."""


class PaqueteYaPublicadoError(Exception):
    def __init__(self) -> None:
        super().__init__("El paquete ya está publicado")


class ComponentesFaltantesError(Exception):
    """Falta transporte o alojamiento (409, con la lista en data)."""

    def __init__(self, faltantes: list[str]) -> None:
        self.faltantes = faltantes
        super().__init__("El paquete no puede publicarse: faltan componentes obligatorios")


class TarifasFaltantesError(Exception):
    """Algún componente vinculado no tiene tarifa (409, con la lista en data)."""

    def __init__(self, componentes: list[str]) -> None:
        self.componentes = componentes
        super().__init__("El paquete no puede publicarse: faltan tarifas de componentes")


class PersistenciaPublicacionError(Exception):
    def __init__(self) -> None:
        super().__init__("No fue posible calcular los costos y publicar el paquete")
