from dataclasses import dataclass
from datetime import date

from gestao_frotas.repositories.fleet_repository import FleetRepository


@dataclass(frozen=True)
class DriverAlert:
    driver_cpf: str
    driver_name: str
    document: str
    expiration_date: date
    days_remaining: int
    window_days: int


class AlertService:
    """Lista vencimentos próximos sem misturar alertas com persistência."""

    def __init__(self, repository: FleetRepository) -> None:
        self.repository = repository

    def expiring_documents(
        self,
        hoje: date | None = None,
    ) -> list[DriverAlert]:
        data_atual = hoje if hoje is not None else date.today()
        alerts: list[DriverAlert] = []
        for driver in self.repository.list_drivers():
            license_days = (driver.license_expiration - data_atual).days
            if license_days <= 60:
                alerts.append(
                    DriverAlert(
                        driver_cpf=driver.cpf,
                        driver_name=driver.name,
                        document="CNH",
                        expiration_date=driver.license_expiration,
                        days_remaining=license_days,
                        window_days=30 if license_days <= 30 else 60,
                    )
                )
            if driver.toxicology_expiration is not None:
                toxicology_days = (
                    driver.toxicology_expiration - data_atual
                ).days
                if toxicology_days <= 60:
                    alerts.append(
                        DriverAlert(
                            driver_cpf=driver.cpf,
                            driver_name=driver.name,
                            document="Exame toxicológico",
                            expiration_date=driver.toxicology_expiration,
                            days_remaining=toxicology_days,
                            window_days=60,
                        )
                    )
        return sorted(
            alerts,
            key=lambda alert: (
                alert.days_remaining,
                alert.expiration_date,
                alert.document,
            ),
        )
