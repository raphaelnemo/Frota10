from dataclasses import dataclass
from datetime import date

from gestao_frotas.domain.enums import (
    PERMISSOES_CATEGORIA,
    CategoriaMotorista,
    StatusMotorista,
)


@dataclass
class Motorista:
    nome: str
    cpf: str
    telefone: str
    status: StatusMotorista
    numero_cnh: str
    categoria_cnh: CategoriaMotorista
    validade_cnh: date
    validade_toxicologico: date | None = None

    def cnh_valida(self, hoje: date | None = None) -> bool:
        data_atual = hoje if hoje is not None else date.today()
        return self.validade_cnh >= data_atual

    def dias_para_vencer_cnh(self, hoje: date | None = None) -> int:
        data_atual = hoje if hoje is not None else date.today()
        return (self.validade_cnh - data_atual).days

    def pode_dirigir(
        self,
        categoria_exigida: CategoriaMotorista,
        hoje: date | None = None,
    ) -> bool:
        return (
            self.status is StatusMotorista.ATIVO
            and self.cnh_valida(hoje)
            and categoria_exigida
            in PERMISSOES_CATEGORIA[self.categoria_cnh]
        )
