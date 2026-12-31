from collections.abc import Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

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


@pytest.fixture
def setup_fleet(
    tmp_path: Path,
) -> Iterator[tuple[FleetRepository, FleetService]]:
    connection = conectar(tmp_path / "test.db")
    criar_tabelas(connection)
    repository = FleetRepository(connection)
    service = FleetService(repository)
    repository.add_vehicle(
        Veiculo(
            plate="TEST-01",
            make_model="Veículo de teste",
            year=2024,
            fuel_type=FuelType.DIESEL,
            tank_capacity_liters=100.0,
            current_odometer_km=1000.0,
            status=VehicleStatus.AVAILABLE,
            acquisition_date=date(2024, 1, 1),
            acquisition_value=Decimal("1000.00"),
        )
    )
    repository.add_driver(
        Motorista(
            name="Motorista de teste",
            cpf="TEST-CPF-1",
            phone="000",
            status=DriverStatus.ACTIVE,
            license_number="TEST-CNH-1",
            license_category=DriverCategory.E,
            license_expiration=date.today() + timedelta(days=365),
        )
    )
    yield repository, service
    connection.close()


def add_fueling(
    service: FleetService,
    when: datetime,
    odometer: float,
    liters: float,
    full: bool,
) -> Abastecimento:
    return service.record_fueling(
        Abastecimento(
            vehicle_plate="TEST-01",
            driver_cpf="TEST-CPF-1",
            occurred_at=when,
            fuel_type=FuelType.DIESEL,
            liters=liters,
            total_value=Decimal("100.00"),
            odometer_km=odometer,
            tank_full=full,
        )
    )


def test_full_tank_consumption_includes_partial_fill(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    repository, service = setup_fleet
    start = datetime(2025, 1, 1, 8)
    add_fueling(service, start, 1000.0, 40.0, True)
    add_fueling(service, start + timedelta(days=1), 1100.0, 10.0, False)
    add_fueling(service, start + timedelta(days=2), 1300.0, 30.0, True)

    interval = ConsumptionService(repository).latest_interval("TEST-01")

    assert interval is not None
    assert interval.liters == 40.0
    assert interval.kilometers_per_liter == 7.5


def test_fuel_is_allocated_by_each_drivers_distance(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    repository, service = setup_fleet
    repository.add_driver(
        Motorista(
            name="Segunda motorista",
            cpf="TEST-CPF-2",
            phone="000",
            status=DriverStatus.ACTIVE,
            license_number="TEST-CNH-2",
            license_category=DriverCategory.E,
            license_expiration=date.today() + timedelta(days=365),
        )
    )
    start = datetime(2025, 1, 1, 8)
    add_fueling(service, start, 1000.0, 40.0, True)
    first = service.start_movement(
        Movimentacao("TEST-01", "TEST-CPF-1", start + timedelta(hours=1), 1000.0, "A")
    )
    service.finish_movement(first.id or 0, start + timedelta(hours=2), 1100.0)
    second = service.start_movement(
        Movimentacao("TEST-01", "TEST-CPF-2", start + timedelta(hours=3), 1100.0, "B")
    )
    service.finish_movement(second.id or 0, start + timedelta(hours=4), 1300.0)
    add_fueling(service, start + timedelta(hours=5), 1300.0, 30.0, True)

    results = ConsumptionService(repository).consumption_by_driver("TEST-01")

    assert [(item.driver_cpf, item.distance_km) for item in results] == [
        ("TEST-CPF-1", 100.0),
        ("TEST-CPF-2", 200.0),
    ]
    assert sum(item.allocated_liters for item in results) == pytest.approx(30.0)
    assert [item.allocated_liters for item in results] == pytest.approx([10.0, 20.0])


def test_expired_license_blocks_movement(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    _, service = setup_fleet
    driver = Motorista(
        name="CNH vencida",
        cpf="TEST-CPF-1",
        phone="000",
        status=DriverStatus.ACTIVE,
        license_number="TEST-CNH-1",
        license_category=DriverCategory.E,
        license_expiration=date.today() - timedelta(days=1),
    )
    service.repository.conexao.execute(
        "UPDATE drivers SET license_expiration = ? WHERE cpf = ?",
        (driver.license_expiration.isoformat(), driver.cpf),
    )
    with pytest.raises(ValueError, match="CNH vencida"):
        service.start_movement(
            Movimentacao(
                "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Destino"
            )
        )


def test_incompatible_category_blocks_movement(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    repository, service = setup_fleet
    repository.conexao.execute(
        "UPDATE drivers SET license_category = 'A' WHERE cpf = ?",
        ("TEST-CPF-1",),
    )
    with pytest.raises(ValueError, match="categoria incompatível"):
        service.start_movement(
            Movimentacao(
                "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Destino"
            )
        )


def test_lower_odometer_is_rejected_for_fueling(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    _, service = setup_fleet
    with pytest.raises(ValueError, match="menor que o último registro"):
        add_fueling(service, datetime.now(), 999.0, 10.0, False)


def test_vehicle_in_route_cannot_leave_again(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    _, service = setup_fleet
    service.start_movement(
        Movimentacao(
            "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Primeiro destino"
        )
    )
    with pytest.raises(ValueError, match="precisa estar disponível"):
        service.start_movement(
            Movimentacao(
                "TEST-01",
                "TEST-CPF-1",
                datetime.now() + timedelta(hours=1),
                1000.0,
                "Segundo destino",
            )
        )


def test_return_odometer_cannot_go_backwards(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    _, service = setup_fleet
    movement = service.start_movement(
        Movimentacao(
            "TEST-01", "TEST-CPF-1", datetime.now(), 1000.0, "Destino"
        )
    )
    with pytest.raises(ValueError, match="Odômetro de retorno"):
        service.finish_movement(
            movement.id or 0,
            datetime.now() + timedelta(hours=1),
            999.0,
        )


def test_departure_odometer_cannot_go_backwards(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    _, service = setup_fleet
    with pytest.raises(ValueError, match="Odômetro de saída"):
        service.start_movement(
            Movimentacao(
                "TEST-01", "TEST-CPF-1", datetime.now(), 999.0, "Destino"
            )
        )


def test_alerts_are_ordered_by_expiration_and_include_toxicology(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    repository, _ = setup_fleet
    today = date(2025, 1, 1)
    repository.conexao.execute(
        """UPDATE drivers SET license_expiration = ?, toxicology_expiration = ?
        WHERE cpf = ?""",
        (
            (today + timedelta(days=20)).isoformat(),
            (today + timedelta(days=10)).isoformat(),
            "TEST-CPF-1",
        ),
    )

    results = AlertService(repository).expiring_documents(today)

    assert [alert.document for alert in results] == [
        "Exame toxicológico",
        "CNH",
    ]
    assert results[1].window_days == 30


def test_plate_and_cpf_are_unique(
    setup_fleet: tuple[FleetRepository, FleetService],
) -> None:
    repository, _ = setup_fleet
    with pytest.raises(ValueError, match="Placa já cadastrada"):
        repository.add_vehicle(
            Veiculo(
                plate="TEST-01",
                make_model="Duplicado",
                year=2024,
                fuel_type=FuelType.DIESEL,
                tank_capacity_liters=100.0,
                current_odometer_km=1000.0,
                status=VehicleStatus.AVAILABLE,
                acquisition_date=date(2024, 1, 1),
                acquisition_value=Decimal("1000.00"),
            )
        )
    with pytest.raises(ValueError, match="CPF já cadastrado"):
        repository.add_driver(
            Motorista(
                name="Duplicado",
                cpf="TEST-CPF-1",
                phone="000",
                status=DriverStatus.ACTIVE,
                license_number="TEST-CNH-2",
                license_category=DriverCategory.E,
                license_expiration=date.today() + timedelta(days=365),
            )
        )
