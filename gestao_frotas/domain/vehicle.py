from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from gestao_frotas.domain.enums import FuelType, VehicleStatus


@dataclass
class Veiculo:
    plate: str
    make_model: str
    year: int
    fuel_type: FuelType
    tank_capacity_liters: float
    current_odometer_km: float
    status: VehicleStatus
    acquisition_date: date
    acquisition_value: Decimal

