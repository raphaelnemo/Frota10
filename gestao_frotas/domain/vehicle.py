from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from gestao_frotas.domain.enums import StatusVeiculo, TipoCombustivel


@dataclass
class Veiculo:
    placa: str
    marca_modelo: str
    ano: int
    tipo_combustivel: TipoCombustivel
    capacidade_tanque_litros: float
    odometro_atual_km: float
    status: StatusVeiculo
    data_aquisicao: date
    valor_aquisicao: Decimal
