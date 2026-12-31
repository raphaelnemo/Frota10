from dataclasses import dataclass
from datetime import datetime


@dataclass
class Movimentacao:
    vehicle_plate: str
    driver_cpf: str
    departed_at: datetime
    departure_odometer_km: float
    destination: str
    returned_at: datetime | None = None
    return_odometer_km: float | None = None
    observations: str = ""
    id: int | None = None

