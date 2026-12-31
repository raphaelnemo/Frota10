from datetime import datetime
from decimal import Decimal

from gestao_frotas.domain.enums import CategoriaMotorista, StatusVeiculo, TipoCombustivel
from gestao_frotas.domain.fueling import Abastecimento
from gestao_frotas.domain.movement import Movimentacao
from gestao_frotas.repositories.fleet_repository import RepositorioFrota


class ServicoFrota:
    """Valida regras de movimentação e abastecimento antes de persistir."""

    def __init__(self, repositorio: RepositorioFrota) -> None:
        self.repositorio = repositorio

    def iniciar_movimentacao(
        self,
        movimentacao: Movimentacao,
        categoria_exigida: CategoriaMotorista = CategoriaMotorista.B,
    ) -> Movimentacao:
        veiculo = self.repositorio.buscar_veiculo(movimentacao.placa_veiculo)
        if veiculo is None:
            raise ValueError(f"Veículo não encontrado: {movimentacao.placa_veiculo}")
        if veiculo.status is not StatusVeiculo.DISPONIVEL:
            raise ValueError(
                "Veículo indisponível: precisa estar disponível para sair."
            )
        if movimentacao.odometro_saida_km < veiculo.odometro_atual_km:
            raise ValueError("Odômetro de saída menor que o último registro.")

        motorista = self.repositorio.buscar_motorista(movimentacao.cpf_motorista)
        if motorista is None:
            raise ValueError(f"Motorista não encontrado: {movimentacao.cpf_motorista}")
        if not motorista.pode_dirigir(categoria_exigida, movimentacao.data_hora_saida.date()):
            raise ValueError(
                "Motorista não pode ser escalado: CNH vencida, status inativo "
                "ou categoria incompatível."
            )
        if movimentacao.data_hora_retorno is not None or movimentacao.odometro_retorno_km is not None:
            raise ValueError("Uma nova movimentação não pode ter dados de retorno.")
        return self.repositorio.registrar_saida(movimentacao)

    def encerrar_movimentacao(
        self,
        id_movimentacao: int,
        data_hora_retorno: datetime,
        odometro_retorno_km: float,
    ) -> Movimentacao:
        movimentacao = self.repositorio.buscar_movimentacao(id_movimentacao)
        if movimentacao is None:
            raise ValueError(f"Movimentação não encontrada: {id_movimentacao}")
        if movimentacao.data_hora_retorno is not None:
            raise ValueError("Movimentação já encerrada.")
        if data_hora_retorno < movimentacao.data_hora_saida:
            raise ValueError("A data/hora de retorno não pode anteceder a saída.")
        veiculo = self.repositorio.buscar_veiculo(movimentacao.placa_veiculo)
        if veiculo is None:
            raise ValueError(f"Veículo não encontrado: {movimentacao.placa_veiculo}")
        if odometro_retorno_km < veiculo.odometro_atual_km:
            raise ValueError("Odômetro de retorno menor que o último registro.")
        return self.repositorio.encerrar_movimentacao(
            id_movimentacao, data_hora_retorno, odometro_retorno_km
        )

    def registrar_abastecimento(self, abastecimento: Abastecimento) -> Abastecimento:
        veiculo = self.repositorio.buscar_veiculo(abastecimento.placa_veiculo)
        if veiculo is None:
            raise ValueError(f"Veículo não encontrado: {abastecimento.placa_veiculo}")
        if self.repositorio.buscar_motorista(abastecimento.cpf_motorista) is None:
            raise ValueError(f"Motorista não encontrado: {abastecimento.cpf_motorista}")
        if abastecimento.odometro_km < veiculo.odometro_atual_km:
            raise ValueError("Odômetro do abastecimento menor que o último registro.")
        if abastecimento.litros <= 0:
            raise ValueError("A quantidade abastecida deve ser maior que zero.")
        if abastecimento.valor_total < Decimal("0"):
            raise ValueError("O valor total não pode ser negativo.")
        if abastecimento.tipo_combustivel is not veiculo.tipo_combustivel and veiculo.tipo_combustivel is not TipoCombustivel.FLEX:
            raise ValueError("Combustível incompatível com o veículo.")
        return self.repositorio.adicionar_abastecimento(abastecimento)
