from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from gestao_frotas.database.connection import conectar
from gestao_frotas.database.schema import criar_tabelas
from gestao_frotas.domain.driver import Motorista
from gestao_frotas.domain.enums import (
    CategoriaMotorista,
    StatusMotorista,
    StatusVeiculo,
    TipoCombustivel,
)
from gestao_frotas.domain.fueling import Abastecimento
from gestao_frotas.domain.movement import Movimentacao
from gestao_frotas.domain.vehicle import Veiculo
from gestao_frotas.repositories.fleet_repository import RepositorioFrota
from gestao_frotas.services.alert_service import ServicoAlertas
from gestao_frotas.services.consumption_service import ServicoConsumo
from gestao_frotas.services.fleet_service import ServicoFrota


def main() -> None:
    caminho_banco = Path(__file__).parent / "gestao_frotas" / "database" / "frota.db"
    conexao = conectar(caminho_banco)
    criar_tabelas(conexao)
    repositorio = RepositorioFrota(conexao)
    frota = ServicoFrota(repositorio)
    consumo = ServicoConsumo(repositorio)
    alertas = ServicoAlertas(repositorio)

    tag_execucao = uuid4().hex[:8].upper()
    placa = f"DEMO-{tag_execucao}"
    cpf_motorista_um = f"TEST-CPF-{tag_execucao}-1"
    cpf_motorista_dois = f"TEST-CPF-{tag_execucao}-2"
    hoje = date.today()
    agora = datetime.now().replace(microsecond=0)
    inicio = agora - timedelta(days=3)

    repositorio.adicionar_veiculo(
        Veiculo(
            placa=placa,
            marca_modelo="Caminhão fictício",
            ano=2024,
            tipo_combustivel=TipoCombustivel.DIESEL,
            capacidade_tanque_litros=200.0,
            odometro_atual_km=1000.0,
            status=StatusVeiculo.DISPONIVEL,
            data_aquisicao=hoje - timedelta(days=300),
            valor_aquisicao=Decimal("250000.00"),
        )
    )
    for cpf, nome, sufixo_cnh, dias_toxicologico in (
        (cpf_motorista_um, "Motorista Fictício 1", "A", 48),
        (cpf_motorista_dois, "Motorista Fictício 2", "B", 90),
    ):
        repositorio.adicionar_motorista(
            Motorista(
                nome=nome,
                cpf=cpf,
                telefone="0000000000",
                status=StatusMotorista.ATIVO,
                numero_cnh=f"TEST-CNH-{tag_execucao}-{sufixo_cnh}",
                categoria_cnh=CategoriaMotorista.E,
                validade_cnh=hoje + timedelta(days=22 if sufixo_cnh == "A" else 120),
                validade_toxicologico=hoje + timedelta(days=dias_toxicologico),
            )
        )

    frota.registrar_abastecimento(
        Abastecimento(
            placa_veiculo=placa,
            cpf_motorista=cpf_motorista_um,
            data_hora_abastecimento=inicio,
            tipo_combustivel=TipoCombustivel.DIESEL,
            litros=50.0,
            valor_total=Decimal("300.00"),
            odometro_km=1000.0,
            tanque_cheio=True,
        )
    )

    primeira_saida = frota.iniciar_movimentacao(
        Movimentacao(
            placa_veiculo=placa,
            cpf_motorista=cpf_motorista_um,
            data_hora_saida=inicio + timedelta(hours=1),
            odometro_saida_km=1000.0,
            destino="Destino fictício A",
        )
    )
    frota.encerrar_movimentacao(
        primeira_saida.id or 0,
        inicio + timedelta(hours=4),
        1100.0,
    )
    frota.registrar_abastecimento(
        Abastecimento(
            placa_veiculo=placa,
            cpf_motorista=cpf_motorista_um,
            data_hora_abastecimento=inicio + timedelta(hours=5),
            tipo_combustivel=TipoCombustivel.DIESEL,
            litros=20.0,
            valor_total=Decimal("120.00"),
            odometro_km=1100.0,
            tanque_cheio=False,
        )
    )

    segunda_saida = frota.iniciar_movimentacao(
        Movimentacao(
            placa_veiculo=placa,
            cpf_motorista=cpf_motorista_dois,
            data_hora_saida=inicio + timedelta(days=1),
            odometro_saida_km=1100.0,
            destino="Destino fictício B",
        )
    )
    frota.encerrar_movimentacao(
        segunda_saida.id or 0,
        inicio + timedelta(days=1, hours=3),
        1300.0,
    )
    frota.registrar_abastecimento(
        Abastecimento(
            placa_veiculo=placa,
            cpf_motorista=cpf_motorista_dois,
            data_hora_abastecimento=inicio + timedelta(days=1, hours=4),
            tipo_combustivel=TipoCombustivel.DIESEL,
            litros=30.0,
            valor_total=Decimal("180.00"),
            odometro_km=1300.0,
            tanque_cheio=True,
        )
    )

    intervalo = consumo.ultimo_intervalo(placa)
    if intervalo is None:
        print("Ainda não há dois abastecimentos de tanque cheio.")
    else:
        print(f"Consumo do veículo {placa}: {intervalo.km_por_litro:.2f} km/L")

    print("Consumo rateado por motorista (distância e litros atribuídos):")
    for resultado in consumo.consumo_por_motorista(placa):
        print(
            f"- {resultado.cpf_motorista}: {resultado.distancia_km:.1f} km, "
            f"{resultado.litros_rateados:.2f} L, "
            f"{resultado.km_por_litro:.2f} km/L"
        )

    print("Alertas de documentos:")
    for alerta in alertas.documentos_a_vencer(hoje):
        if alerta.cpf_motorista not in {cpf_motorista_um, cpf_motorista_dois}:
            continue
        print(
            f"- {alerta.nome_motorista}: {alerta.documento} vence em "
            f"{alerta.dias_restantes} dia(s) ({alerta.data_validade.isoformat()})"
        )
    conexao.close()


if __name__ == "__main__":
    main()
