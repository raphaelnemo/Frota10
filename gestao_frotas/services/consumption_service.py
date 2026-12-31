from dataclasses import dataclass
from datetime import datetime

from gestao_frotas.domain.fueling import Abastecimento
from gestao_frotas.repositories.fleet_repository import FleetRepository


@dataclass(frozen=True)
class ConsumptionInterval:
    start_odometer_km: float
    end_odometer_km: float
    start_at: datetime
    end_at: datetime
    liters: float
    kilometers_per_liter: float


@dataclass(frozen=True)
class DriverConsumption:
    driver_cpf: str
    distance_km: float
    allocated_liters: float
    kilometers_per_liter: float


class ConsumptionService:
    """Calcula consumo entre abastecimentos completos e rateia por distância."""

    def __init__(self, repository: FleetRepository) -> None:
        self.repository = repository

    def latest_interval(self, plate: str) -> ConsumptionInterval | None:
        fuelings = self.repository.list_fuelings(plate)
        previous_full: Abastecimento | None = None
        liters_since_full = 0.0
        latest: ConsumptionInterval | None = None

        for fueling in fuelings:
            liters_since_full += fueling.liters
            if not fueling.tank_full:
                continue
            if previous_full is not None:
                distance = fueling.odometer_km - previous_full.odometer_km
                if distance > 0 and liters_since_full > 0:
                    latest = ConsumptionInterval(
                        start_odometer_km=previous_full.odometer_km,
                        end_odometer_km=fueling.odometer_km,
                        start_at=previous_full.occurred_at,
                        end_at=fueling.occurred_at,
                        liters=liters_since_full,
                        kilometers_per_liter=distance / liters_since_full,
                    )
            previous_full = fueling
            liters_since_full = 0.0
        return latest

    def consumption_by_driver(self, plate: str) -> list[DriverConsumption]:
        interval = self.latest_interval(plate)
        if interval is None:
            return []

        distances: dict[str, float] = {}
        for movement in self.repository.list_movements(plate):
            if (
                movement.returned_at is None
                or movement.return_odometer_km is None
                or movement.departed_at < interval.start_at
                or movement.returned_at > interval.end_at
            ):
                continue
            distance = movement.return_odometer_km - movement.departure_odometer_km
            distances[movement.driver_cpf] = (
                distances.get(movement.driver_cpf, 0.0) + distance
            )

        total_distance = sum(distances.values())
        if total_distance <= 0:
            return []

        return [
            DriverConsumption(
                driver_cpf=cpf,
                distance_km=distance,
                allocated_liters=interval.liters * distance / total_distance,
                kilometers_per_liter=(
                    distance / (interval.liters * distance / total_distance)
                ),
            )
            for cpf, distance in sorted(distances.items())
        ]
