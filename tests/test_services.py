from collections.abc import Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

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


@pytest.fixture
def configurar_frota(
    tmp_path: Path,
) -> Iterator[tuple[RepositorioFrota, ServicoFrota]]:
    conexao = conectar(tmp_path / "test.db")
    criar_tabelas(conexao)
    repositorio = RepositorioFrota(conexao)
    servico = ServicoFrota(repositorio)
    repositorio.adicionar_veiculo(
        Veiculo(
            placa="TEST-01",
            marca_modelo="Veículo de teste",
            ano=2024,
            tipo_combustivel=TipoCombustivel.DIESEL,
            capacidade_tanque_litros=100.0,
            odometro_atual_km=1000.0,
            status=StatusVeiculo.DISPONIVEL,
            data_aquisicao=date(2024, 1, 1),
            valor_aquisicao=Decimal("1000.00"),
        )
    )
    repositorio.adicionar_motorista(
        Motorista(
            nome="Motorista de teste",
            cpf="TEST-CPF-1",
            telefone="000",
            status=StatusMotorista.ATIVO,
            numero_cnh="TEST-CNH-1",
            categoria_cnh=CategoriaMotorista.E,
            validade_cnh=date.today() + timedelta(days=365),
        )
    )
    yield repositorio, servico
    conexao.close()


def adicionar_abastecimento(
    servico: ServicoFrota,
    quando: datetime,
    odometro: float,
    litros: float,
    tanque_cheio: bool,
) -> Abastecimento:
    return servico.registrar_abastecimento(
        Abastecimento(
            placa_veiculo="TEST-01",
            cpf_motorista="TEST-CPF-1",
            data_hora_abastecimento=quando,
            tipo_combustivel=TipoCombustivel.DIESEL,
            litros=litros,
            valor_total=Decimal("100.00"),
            odometro_km=odometro,
            tanque_cheio=tanque_cheio,
        )
    )


def test_consumo_tanque_cheio_inclui_abastecimento_parcial(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    repositorio, servico = configurar_frota
    inicio = datetime(2025, 1, 1, 8)
    adicionar_abastecimento(servico, inicio, 1000.0, 40.0, True)
    adicionar_abastecimento(servico, inicio + timedelta(days=1), 1100.0, 10.0, False)
    adicionar_abastecimento(servico, inicio + timedelta(days=2), 1300.0, 30.0, True)

    intervalo = ServicoConsumo(repositorio).ultimo_intervalo("TEST-01")

    assert intervalo is not None
    assert intervalo.litros == 40.0
    assert intervalo.km_por_litro == 7.5


def test_combustivel_e_rateado_pela_distancia_de_cada_motorista(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    repositorio, servico = configurar_frota
    repositorio.adicionar_motorista(
        Motorista(
            nome="Segunda motorista",
            cpf="TEST-CPF-2",
            telefone="000",
            status=StatusMotorista.ATIVO,
            numero_cnh="TEST-CNH-2",
            categoria_cnh=CategoriaMotorista.E,
            validade_cnh=date.today() + timedelta(days=365),
        )
    )
    inicio = datetime(2025, 1, 1, 8)
    adicionar_abastecimento(servico, inicio, 1000.0, 40.0, True)
    primeira = servico.iniciar_movimentacao(
        Movimentacao("TEST-01", "TEST-CPF-1", inicio + timedelta(hours=1), 1000.0, "A")
    )
    servico.encerrar_movimentacao(primeira.id or 0, inicio + timedelta(hours=2), 1100.0)
    segunda = servico.iniciar_movimentacao(
        Movimentacao("TEST-01", "TEST-CPF-2", inicio + timedelta(hours=3), 1100.0, "B")
    )
    servico.encerrar_movimentacao(segunda.id or 0, inicio + timedelta(hours=4), 1300.0)
    adicionar_abastecimento(servico, inicio + timedelta(hours=5), 1300.0, 30.0, True)

    resultados = ServicoConsumo(repositorio).consumo_por_motorista("TEST-01")

    assert [(item.cpf_motorista, item.distancia_km) for item in resultados] == [
        ("TEST-CPF-1", 100.0),
        ("TEST-CPF-2", 200.0),
    ]
    assert sum(item.litros_rateados for item in resultados) == pytest.approx(30.0)
    assert [item.litros_rateados for item in resultados] == pytest.approx([10.0, 20.0])


def test_cnh_vencida_bloqueia_movimentacao(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    _, servico = configurar_frota
    motorista = Motorista(
        nome="CNH vencida",
        cpf="TEST-CPF-1",
        telefone="000",
        status=StatusMotorista.ATIVO,
        numero_cnh="TEST-CNH-1",
        categoria_cnh=CategoriaMotorista.E,
        validade_cnh=date.today() - timedelta(days=1),
    )
    servico.repositorio.conexao.execute(
        "UPDATE motoristas SET validade_cnh = ? WHERE cpf = ?",
        (motorista.validade_cnh.isoformat(), motorista.cpf),
    )
    with pytest.raises(ValueError, match="CNH vencida"):
        servico.iniciar_movimentacao(
            Movimentacao(
                "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Destino"
            )
        )


def test_categoria_incompativel_bloqueia_movimentacao(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    repositorio, servico = configurar_frota
    repositorio.conexao.execute(
        "UPDATE motoristas SET categoria_cnh = 'A' WHERE cpf = ?",
        ("TEST-CPF-1",),
    )
    with pytest.raises(ValueError, match="categoria incompatível"):
        servico.iniciar_movimentacao(
            Movimentacao(
                "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Destino"
            )
        )


def test_odometro_menor_e_rejeitado_no_abastecimento(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    _, servico = configurar_frota
    with pytest.raises(ValueError, match="menor que o último registro"):
        adicionar_abastecimento(servico, datetime.now(), 999.0, 10.0, False)


def test_veiculo_em_rota_nao_pode_sair_novamente(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    _, servico = configurar_frota
    servico.iniciar_movimentacao(
        Movimentacao(
            "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Primeiro destino"
        )
    )
    with pytest.raises(ValueError, match="precisa estar disponível"):
        servico.iniciar_movimentacao(
            Movimentacao(
                "TEST-01",
                "TEST-CPF-1",
                datetime.now() + timedelta(hours=1),
                1000.0,
                "Segundo destino",
            )
        )


def test_odometro_retorno_nao_pode_retroceder(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    _, servico = configurar_frota
    movimentacao = servico.iniciar_movimentacao(
        Movimentacao(
            "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Destino"
        )
    )
    with pytest.raises(ValueError, match="Odômetro de retorno"):
        servico.encerrar_movimentacao(
            movimentacao.id or 0,
            datetime.now() + timedelta(hours=1),
            999.0,
        )


def test_odometro_saida_nao_pode_retroceder(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    _, servico = configurar_frota
    with pytest.raises(ValueError, match="Odômetro de saída"):
        servico.iniciar_movimentacao(
            Movimentacao(
                "TEST-01", "TEST-CPF-1", datetime.now(), 999.0, "Destino"
            )
        )


def test_alertas_sao_ordenados_por_vencimento_e_incluem_toxicologico(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    repositorio, _ = configurar_frota
    hoje = date(2025, 1, 1)
    repositorio.conexao.execute(
        """UPDATE motoristas SET validade_cnh = ?, validade_toxicologico = ?
        WHERE cpf = ?""",
        (
            (hoje + timedelta(days=20)).isoformat(),
            (hoje + timedelta(days=10)).isoformat(),
            "TEST-CPF-1",
        ),
    )

    resultados = ServicoAlertas(repositorio).documentos_a_vencer(hoje)

    assert [alerta.documento for alerta in resultados] == [
        "Exame toxicológico",
        "CNH",
    ]
    assert resultados[1].janela_dias == 30


def test_placa_e_cpf_sao_unicos(
    configurar_frota: tuple[RepositorioFrota, ServicoFrota],
) -> None:
    repositorio, _ = configurar_frota
    with pytest.raises(ValueError, match="Placa já cadastrada"):
        repositorio.adicionar_veiculo(
            Veiculo(
                placa="TEST-01",
                marca_modelo="Duplicado",
                ano=2024,
                tipo_combustivel=TipoCombustivel.DIESEL,
                capacidade_tanque_litros=100.0,
                odometro_atual_km=1000.0,
                status=StatusVeiculo.DISPONIVEL,
                data_aquisicao=date(2024, 1, 1),
                valor_aquisicao=Decimal("1000.00"),
            )
        )
    with pytest.raises(ValueError, match="CPF já cadastrado"):
        repositorio.adicionar_motorista(
            Motorista(
                nome="Duplicado",
                cpf="TEST-CPF-1",
                telefone="000",
                status=StatusMotorista.ATIVO,
                numero_cnh="TEST-CNH-2",
                categoria_cnh=CategoriaMotorista.E,
                validade_cnh=date.today() + timedelta(days=365),
            )
        )
