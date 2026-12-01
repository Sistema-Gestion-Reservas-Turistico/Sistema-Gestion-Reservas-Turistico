"""Base para sembrar categorías de parámetros al arrancar."""

from app.domain.entities.categoria_parametro import CategoriaParametro
from app.domain.exceptions.categorias_parametros import (
    CategoriaParametroDuplicadaError,
)
from app.domain.exceptions.valores_categorias_domain import (
    ValorCategoriaDuplicadoError,
)
from app.domain.interfaces.categorias_parametros_domain import (
    CategoriaParametroRepository,
)
from app.domain.interfaces.valores_categorias_domain import ValoresCategoriaRepository


class SembradorParametros:
    """Siembra categorías de parámetros con sus valores iniciales.

    Cada subclase define ``DEFINICIONES``: tuplas (clave, nombre,
    descripción, [(código, nombre), ...]). Es idempotente: no duplica
    categorías ni valores que ya existan.
    """

    DEFINICIONES: tuple = ()

    def __init__(
        self,
        categorias: CategoriaParametroRepository,
        valores: ValoresCategoriaRepository,
    ) -> None:
        self._categorias = categorias
        self._valores = valores

    def ejecutar(self) -> None:
        for clave, nombre, descripcion, valores_iniciales in self.DEFINICIONES:
            self._asegurar_categoria(clave, nombre, descripcion)
            existentes = {
                valor.codigo.casefold() for valor in self._valores.listar(clave)
            }
            for orden, (codigo, nombre_valor) in enumerate(valores_iniciales, start=1):
                if codigo.casefold() in existentes:
                    continue
                try:
                    self._valores.crear(
                        categoria=clave,
                        codigo=codigo,
                        nombre=nombre_valor,
                        descripcion=nombre_valor,
                        orden=orden,
                    )
                except ValorCategoriaDuplicadoError:
                    continue

    def _asegurar_categoria(self, clave: str, nombre: str, descripcion: str) -> None:
        if any(
            item.clave.casefold() == clave.casefold()
            for item in self._categorias.listar()
        ):
            return
        try:
            self._categorias.crear(
                CategoriaParametro(id=0, clave=clave, nombre=nombre, descripcion=descripcion)
            )
        except CategoriaParametroDuplicadaError:
            pass
