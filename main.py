from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from gestao_frotas.database.connection import conectar
from gestao_frotas.database.schema import criar_tabelas
from gestao_frotas.domain.driver import Motorista
from gestao_frotas.domain.enums import (
    DriverCategory,
    DriverStatus,
    FuelType,
    VehicleStatus,
)
from gestao_frotas.domain.fueling import Abastecimento
from gestao_frotas.domain.movement import Movimentacao
from gestao_frotas.domain.vehicle import Veiculo
from gestao_frotas.repositories.fleet_repository import FleetRepository
from gestao_frotas.services.alert_service import AlertService
from gestao_frotas.services.consumption_service import ConsumptionService
from gestao_frotas.services.fleet_service import FleetService


def main() -> None:
    database_path = Path(__file__).parent / "gestao_frotas" / "database" / "frota.db"
    connection = conectar(database_path)
    criar_tabelas(connection)
    repository = FleetRepository(connection)
    fleet = FleetService(repository)
    consumption = ConsumptionService(repository)
    alerts = AlertService(repository)

    run_tag = uuid4().hex[:8].upper()
    plate = f"DEMO-{run_tag}"
    driver_one_cpf = f"TEST-CPF-{run_tag}-1"
    driver_two_cpf = f"TEST-CPF-{run_tag}-2"
    today = date.today()
    now = datetime.now().replace(microsecond=0)
    start = now - timedelta(days=3)

    repository.add_vehicle(
        Veiculo(
            plate=plate,
            make_model="Caminhão fictício",
            year=2024,
            fuel_type=FuelType.DIESEL,
            tank_capacity_liters=200.0,
            current_odometer_km=1000.0,
            status=VehicleStatus.AVAILABLE,
            acquisition_date=today - timedelta(days=300),
            acquisition_value=Decimal("250000.00"),
        )
    )
    for cpf, name, license_suffix, tox_days in (
        (driver_one_cpf, "Motorista Fictício 1", "A", 48),
        (driver_two_cpf, "Motorista Fictício 2", "B", 90),
    ):
        repository.add_driver(
            Motorista(
                name=name,
                cpf=cpf,
                phone="0000000000",
                status=DriverStatus.ACTIVE,
                license_number=f"TEST-CNH-{run_tag}-{license_suffix}",
                license_category=DriverCategory.E,
                license_expiration=today + timedelta(days=22 if license_suffix == "A" else 120),
                toxicology_expiration=today + timedelta(days=tox_days),
            )
        )

    fleet.record_fueling(
        Abastecimento(
            vehicle_plate=plate,
            driver_cpf=driver_one_cpf,
            occurred_at=start,
            fuel_type=FuelType.DIESEL,
            liters=50.0,
            total_value=Decimal("300.00"),
            odometer_km=1000.0,
            tank_full=True,
        )
    )

    first_departure = fleet.start_movement(
        Movimentacao(
            vehicle_plate=plate,
            driver_cpf=driver_one_cpf,
            departed_at=start + timedelta(hours=1),
            departure_odometer_km=1000.0,
            destination="Destino fictício A",
        )
    )
    fleet.finish_movement(
        first_departure.id or 0,
        start + timedelta(hours=4),
        1100.0,
    )
    fleet.record_fueling(
        Abastecimento(
            vehicle_plate=plate,
            driver_cpf=driver_one_cpf,
            occurred_at=start + timedelta(hours=5),
            fuel_type=FuelType.DIESEL,
            liters=20.0,
            total_value=Decimal("120.00"),
            odometer_km=1100.0,
            tank_full=False,
        )
    )

    second_departure = fleet.start_movement(
        Movimentacao(
            vehicle_plate=plate,
            driver_cpf=driver_two_cpf,
            departed_at=start + timedelta(days=1),
            departure_odometer_km=1100.0,
            destination="Destino fictício B",
        )
    )
    fleet.finish_movement(
        second_departure.id or 0,
        start + timedelta(days=1, hours=3),
        1300.0,
    )
    fleet.record_fueling(
        Abastecimento(
            vehicle_plate=plate,
            driver_cpf=driver_two_cpf,
            occurred_at=start + timedelta(days=1, hours=4),
            fuel_type=FuelType.DIESEL,
            liters=30.0,
            total_value=Decimal("180.00"),
            odometer_km=1300.0,
            tank_full=True,
        )
    )

    interval = consumption.latest_interval(plate)
    if interval is None:
        print("Ainda não há dois abastecimentos de tanque cheio.")
    else:
        print(f"Consumo do veículo {plate}: {interval.kilometers_per_liter:.2f} km/L")

    print("Consumo rateado por motorista (distância e litros atribuídos):")
    for result in consumption.consumption_by_driver(plate):
        print(
            f"- {result.driver_cpf}: {result.distance_km:.1f} km, "
            f"{result.allocated_liters:.2f} L, "
            f"{result.kilometers_per_liter:.2f} km/L"
        )

    print("Alertas de documentos:")
    for alert in alerts.expiring_documents(today):
        if alert.driver_cpf not in {driver_one_cpf, driver_two_cpf}:
            continue
        print(
            f"- {alert.driver_name}: {alert.document} vence em "
            f"{alert.days_remaining} dia(s) ({alert.expiration_date.isoformat()})"
        )
    connection.close()


if __name__ == "__main__":
    main()
