import sqlite3
from datetime import date, datetime
from decimal import Decimal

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


class RepositorioFrota:
    """Converte entidades para linhas SQLite e linhas de volta para entidades."""

    def __init__(self, conexao: sqlite3.Connection) -> None:
        self.conexao = conexao

    def adicionar_veiculo(self, veiculo: Veiculo) -> None:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO veiculos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        veiculo.placa,
                        veiculo.marca_modelo,
                        veiculo.ano,
                        veiculo.tipo_combustivel.value,
                        veiculo.capacidade_tanque_litros,
                        veiculo.odometro_atual_km,
                        veiculo.status.value,
                        veiculo.data_aquisicao.isoformat(),
                        str(veiculo.valor_aquisicao),
                    ),
                )
        except sqlite3.IntegrityError as erro:
            if "veiculos.placa" in str(erro):
                raise ValueError(f"Placa já cadastrada: {veiculo.placa}") from erro
            raise

    def adicionar_motorista(self, motorista: Motorista) -> None:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO motoristas VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        motorista.cpf,
                        motorista.nome,
                        motorista.telefone,
                        motorista.status.value,
                        motorista.numero_cnh,
                        motorista.categoria_cnh.value,
                        motorista.validade_cnh.isoformat(),
                        (
                            motorista.validade_toxicologico.isoformat()
                            if motorista.validade_toxicologico
                            else None
                        ),
                    ),
                )
        except sqlite3.IntegrityError as erro:
            if "motoristas.cpf" in str(erro):
                raise ValueError(f"CPF já cadastrado: {motorista.cpf}") from erro
            raise

    def buscar_veiculo(self, placa: str) -> Veiculo | None:
        linha = self.conexao.execute(
            "SELECT * FROM veiculos WHERE placa = ?", (placa,)
        ).fetchone()
        if linha is None:
            return None
        return Veiculo(
            placa=linha["placa"],
            marca_modelo=linha["marca_modelo"],
            ano=linha["ano"],
            tipo_combustivel=TipoCombustivel(linha["tipo_combustivel"]),
            capacidade_tanque_litros=linha["capacidade_tanque_litros"],
            odometro_atual_km=linha["odometro_atual_km"],
            status=StatusVeiculo(linha["status"]),
            data_aquisicao=date.fromisoformat(linha["data_aquisicao"]),
            valor_aquisicao=Decimal(linha["valor_aquisicao"]),
        )

    def buscar_motorista(self, cpf: str) -> Motorista | None:
        linha = self.conexao.execute(
            "SELECT * FROM motoristas WHERE cpf = ?", (cpf,)
        ).fetchone()
        if linha is None:
            return None
        return Motorista(
            nome=linha["nome"],
            cpf=linha["cpf"],
            telefone=linha["telefone"],
            status=StatusMotorista(linha["status"]),
            numero_cnh=linha["numero_cnh"],
            categoria_cnh=CategoriaMotorista(linha["categoria_cnh"]),
            validade_cnh=date.fromisoformat(linha["validade_cnh"]),
            validade_toxicologico=(
                date.fromisoformat(linha["validade_toxicologico"])
                if linha["validade_toxicologico"]
                else None
            ),
        )

    def registrar_saida(self, movimentacao: Movimentacao) -> Movimentacao:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO movimentacoes
                    (placa_veiculo, cpf_motorista, data_hora_saida,
                     odometro_saida_km, data_hora_retorno, odometro_retorno_km,
                     destino, observacoes)
                    VALUES (?, ?, ?, ?, NULL, NULL, ?, ?)""",
                    (
                        movimentacao.placa_veiculo,
                        movimentacao.cpf_motorista,
                        movimentacao.data_hora_saida.isoformat(),
                        movimentacao.odometro_saida_km,
                        movimentacao.destino,
                        movimentacao.observacoes,
                    ),
                )
                id_movimentacao = self.conexao.execute(
                    "SELECT last_insert_rowid()"
                ).fetchone()[0]
                self.conexao.execute(
                    """UPDATE veiculos
                    SET status = ?, odometro_atual_km = ?
                    WHERE placa = ?""",
                    (
                        StatusVeiculo.EM_ROTA.value,
                        movimentacao.odometro_saida_km,
                        movimentacao.placa_veiculo,
                    ),
                )
        except sqlite3.IntegrityError as erro:
            raise ValueError(f"Não foi possível registrar a saída: {erro}") from erro
        movimentacao.id = int(id_movimentacao)
        return movimentacao

    def buscar_movimentacao(self, id_movimentacao: int) -> Movimentacao | None:
        linha = self.conexao.execute(
            "SELECT * FROM movimentacoes WHERE id = ?", (id_movimentacao,)
        ).fetchone()
        return self._movimentacao_da_linha(linha) if linha is not None else None

    def encerrar_movimentacao(
        self,
        id_movimentacao: int,
        data_hora_retorno: datetime,
        odometro_retorno_km: float,
    ) -> Movimentacao:
        with self.conexao:
            self.conexao.execute(
                """UPDATE movimentacoes
                SET data_hora_retorno = ?, odometro_retorno_km = ?
                WHERE id = ? AND data_hora_retorno IS NULL""",
                (
                    data_hora_retorno.isoformat(),
                    odometro_retorno_km,
                    id_movimentacao,
                ),
            )
            if self.conexao.execute("SELECT changes()").fetchone()[0] != 1:
                raise ValueError("Movimentação inexistente ou já encerrada.")
            linha = self.conexao.execute(
                "SELECT placa_veiculo FROM movimentacoes WHERE id = ?", (id_movimentacao,)
            ).fetchone()
            self.conexao.execute(
                """UPDATE veiculos
                SET status = ?, odometro_atual_km = ?
                WHERE placa = ?""",
                (
                    StatusVeiculo.DISPONIVEL.value,
                    odometro_retorno_km,
                    linha["placa_veiculo"],
                ),
            )
        movimentacao = self.buscar_movimentacao(id_movimentacao)
        if movimentacao is None:
            raise RuntimeError("Movimentação desapareceu após o encerramento.")
        return movimentacao

    def adicionar_abastecimento(self, abastecimento: Abastecimento) -> Abastecimento:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO abastecimentos
                    (placa_veiculo, cpf_motorista, data_hora_abastecimento, tipo_combustivel, litros,
                     valor_total, odometro_km, tanque_cheio)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        abastecimento.placa_veiculo,
                        abastecimento.cpf_motorista,
                        abastecimento.data_hora_abastecimento.isoformat(),
                        abastecimento.tipo_combustivel.value,
                        abastecimento.litros,
                        str(abastecimento.valor_total),
                        abastecimento.odometro_km,
                        int(abastecimento.tanque_cheio),
                    ),
                )
                id_abastecimento = self.conexao.execute(
                    "SELECT last_insert_rowid()"
                ).fetchone()[0]
                self.conexao.execute(
                    "UPDATE veiculos SET odometro_atual_km = ? WHERE placa = ?",
                    (abastecimento.odometro_km, abastecimento.placa_veiculo),
                )
        except sqlite3.IntegrityError as erro:
            raise ValueError(f"Não foi possível registrar o abastecimento: {erro}") from erro
        abastecimento.id = int(id_abastecimento)
        return abastecimento

    def listar_abastecimentos(self, placa: str) -> list[Abastecimento]:
        linhas = self.conexao.execute(
            """SELECT * FROM abastecimentos WHERE placa_veiculo = ?
            ORDER BY data_hora_abastecimento, id""",
            (placa,),
        ).fetchall()
        return [
            Abastecimento(
                id=linha["id"],
                placa_veiculo=linha["placa_veiculo"],
                cpf_motorista=linha["cpf_motorista"],
                data_hora_abastecimento=datetime.fromisoformat(linha["data_hora_abastecimento"]),
                tipo_combustivel=TipoCombustivel(linha["tipo_combustivel"]),
                litros=linha["litros"],
                valor_total=Decimal(linha["valor_total"]),
                odometro_km=linha["odometro_km"],
                tanque_cheio=bool(linha["tanque_cheio"]),
            )
            for linha in linhas
        ]

    def listar_movimentacoes(self, placa: str | None = None) -> list[Movimentacao]:
        if placa is None:
            linhas = self.conexao.execute(
                "SELECT * FROM movimentacoes ORDER BY data_hora_saida, id"
            ).fetchall()
        else:
            linhas = self.conexao.execute(
                """SELECT * FROM movimentacoes WHERE placa_veiculo = ?
                ORDER BY data_hora_saida, id""",
                (placa,),
            ).fetchall()
        return [self._movimentacao_da_linha(linha) for linha in linhas]

    def listar_motoristas(self) -> list[Motorista]:
        linhas = self.conexao.execute("SELECT cpf FROM motoristas ORDER BY nome").fetchall()
        motoristas = [self.buscar_motorista(linha["cpf"]) for linha in linhas]
        return [motorista for motorista in motoristas if motorista is not None]

    @staticmethod
    def _movimentacao_da_linha(linha: sqlite3.Row) -> Movimentacao:
        return Movimentacao(
            id=linha["id"],
            placa_veiculo=linha["placa_veiculo"],
            cpf_motorista=linha["cpf_motorista"],
            data_hora_saida=datetime.fromisoformat(linha["data_hora_saida"]),
            odometro_saida_km=linha["odometro_saida_km"],
            data_hora_retorno=(
                datetime.fromisoformat(linha["data_hora_retorno"])
                if linha["data_hora_retorno"]
                else None
            ),
            odometro_retorno_km=linha["odometro_retorno_km"],
            destino=linha["destino"],
            observacoes=linha["observacoes"],
        )
