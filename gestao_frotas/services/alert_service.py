from dataclasses import dataclass
from datetime import date

from gestao_frotas.repositories.fleet_repository import RepositorioFrota


@dataclass(frozen=True)
class AlertaMotorista:
    cpf_motorista: str
    nome_motorista: str
    documento: str
    data_validade: date
    dias_restantes: int
    janela_dias: int


class ServicoAlertas:
    """Lista vencimentos próximos sem misturar alertas com persistência."""

    def __init__(self, repositorio: RepositorioFrota) -> None:
        self.repositorio = repositorio

    def documentos_a_vencer(
        self,
        hoje: date | None = None,
    ) -> list[AlertaMotorista]:
        data_atual = hoje if hoje is not None else date.today()
        alertas: list[AlertaMotorista] = []
        for motorista in self.repositorio.listar_motoristas():
            dias_cnh = (motorista.validade_cnh - data_atual).days
            if dias_cnh <= 60:
                alertas.append(
                    AlertaMotorista(
                        cpf_motorista=motorista.cpf,
                        nome_motorista=motorista.nome,
                        documento="CNH",
                        data_validade=motorista.validade_cnh,
                        dias_restantes=dias_cnh,
                        janela_dias=30 if dias_cnh <= 30 else 60,
                    )
                )
            if motorista.validade_toxicologico is not None:
                dias_toxicologico = (
                    motorista.validade_toxicologico - data_atual
                ).days
                if dias_toxicologico <= 60:
                    alertas.append(
                        AlertaMotorista(
                            cpf_motorista=motorista.cpf,
                            nome_motorista=motorista.nome,
                            documento="Exame toxicológico",
                            data_validade=motorista.validade_toxicologico,
                            dias_restantes=dias_toxicologico,
                            janela_dias=60,
                        )
                    )
        return sorted(
            alertas,
            key=lambda alerta: (
                alerta.dias_restantes,
                alerta.data_validade,
                alerta.documento,
            ),
        )
