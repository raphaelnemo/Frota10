from dataclasses import dataclass
from datetime import datetime


@dataclass
class Movimentacao:
    placa_veiculo: str
    cpf_motorista: str
    data_hora_saida: datetime
    odometro_saida_km: float
    destino: str
    data_hora_retorno: datetime | None = None
    odometro_retorno_km: float | None = None
    observacoes: str = ""
    id: int | None = None
