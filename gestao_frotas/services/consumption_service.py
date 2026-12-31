from dataclasses import dataclass
from datetime import datetime

from gestao_frotas.domain.fueling import Abastecimento
from gestao_frotas.repositories.fleet_repository import RepositorioFrota


@dataclass(frozen=True)
class IntervaloConsumo:
    odometro_inicial_km: float
    odometro_final_km: float
    inicio_em: datetime
    fim_em: datetime
    litros: float
    km_por_litro: float


@dataclass(frozen=True)
class ConsumoMotorista:
    cpf_motorista: str
    distancia_km: float
    litros_rateados: float
    km_por_litro: float


class ServicoConsumo:
    """Calcula consumo entre abastecimentos completos e rateia por distância."""

    def __init__(self, repositorio: RepositorioFrota) -> None:
        self.repositorio = repositorio

    def ultimo_intervalo(self, placa: str) -> IntervaloConsumo | None:
        abastecimentos = self.repositorio.listar_abastecimentos(placa)
        ultimo_tanque_cheio: Abastecimento | None = None
        litros_desde_cheio = 0.0
        ultimo: IntervaloConsumo | None = None

        for abastecimento in abastecimentos:
            litros_desde_cheio += abastecimento.litros
            if not abastecimento.tanque_cheio:
                continue
            if ultimo_tanque_cheio is not None:
                distancia = abastecimento.odometro_km - ultimo_tanque_cheio.odometro_km
                if distancia > 0 and litros_desde_cheio > 0:
                    ultimo = IntervaloConsumo(
                        odometro_inicial_km=ultimo_tanque_cheio.odometro_km,
                        odometro_final_km=abastecimento.odometro_km,
                        inicio_em=ultimo_tanque_cheio.data_hora_abastecimento,
                        fim_em=abastecimento.data_hora_abastecimento,
                        litros=litros_desde_cheio,
                        km_por_litro=distancia / litros_desde_cheio,
                    )
            ultimo_tanque_cheio = abastecimento
            litros_desde_cheio = 0.0
        return ultimo

    def consumo_por_motorista(self, placa: str) -> list[ConsumoMotorista]:
        intervalo = self.ultimo_intervalo(placa)
        if intervalo is None:
            return []

        distancias: dict[str, float] = {}
        for movimentacao in self.repositorio.listar_movimentacoes(placa):
            if (
                movimentacao.data_hora_retorno is None
                or movimentacao.odometro_retorno_km is None
                or movimentacao.data_hora_saida < intervalo.inicio_em
                or movimentacao.data_hora_retorno > intervalo.fim_em
            ):
                continue
            distancia = movimentacao.odometro_retorno_km - movimentacao.odometro_saida_km
            distancias[movimentacao.cpf_motorista] = (
                distancias.get(movimentacao.cpf_motorista, 0.0) + distancia
            )

        distancia_total = sum(distancias.values())
        if distancia_total <= 0:
            return []

        return [
            ConsumoMotorista(
                cpf_motorista=cpf,
                distancia_km=distancia,
                litros_rateados=intervalo.litros * distancia / distancia_total,
                km_por_litro=(
                    distancia / (intervalo.litros * distancia / distancia_total)
                ),
            )
            for cpf, distancia in sorted(distancias.items())
        ]
