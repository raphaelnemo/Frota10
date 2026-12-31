from enum import Enum


class TipoCombustivel(str, Enum):
    GASOLINA = "gasolina"
    ETANOL = "etanol"
    DIESEL = "diesel"
    ELETRICO = "eletrico"
    FLEX = "flex"


class StatusVeiculo(str, Enum):
    DISPONIVEL = "disponivel"
    EM_ROTA = "em_rota"
    EM_MANUTENCAO = "em_manutencao"
    INATIVO = "inativo"


class StatusMotorista(str, Enum):
    ATIVO = "ativo"
    FERIAS = "ferias"
    AFASTADO = "afastado"
    DESLIGADO = "desligado"


class CategoriaMotorista(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


PERMISSOES_CATEGORIA: dict[CategoriaMotorista, frozenset[CategoriaMotorista]] = {
    CategoriaMotorista.A: frozenset({CategoriaMotorista.A}),
    CategoriaMotorista.B: frozenset({CategoriaMotorista.B}),
    CategoriaMotorista.C: frozenset({CategoriaMotorista.B, CategoriaMotorista.C}),
    CategoriaMotorista.D: frozenset(
        {CategoriaMotorista.B, CategoriaMotorista.C, CategoriaMotorista.D}
    ),
    CategoriaMotorista.E: frozenset(CategoriaMotorista),
}
