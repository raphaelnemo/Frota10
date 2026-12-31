from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from gestao_frotas.domain.enums import TipoCombustivel


@dataclass
class Abastecimento:
    placa_veiculo: str
    cpf_motorista: str
    data_hora_abastecimento: datetime
    tipo_combustivel: TipoCombustivel
    litros: float
    valor_total: Decimal
    odometro_km: float
    tanque_cheio: bool
    id: int | None = None
