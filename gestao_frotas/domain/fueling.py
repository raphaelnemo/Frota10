from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from gestao_frotas.domain.enums import FuelType


@dataclass
class Abastecimento:
    vehicle_plate: str
    driver_cpf: str
    occurred_at: datetime
    fuel_type: FuelType
    liters: float
    total_value: Decimal
    odometer_km: float
    tank_full: bool
    id: int | None = None
