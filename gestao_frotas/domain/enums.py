from enum import Enum


class FuelType(str, Enum):
    GASOLINE = "gasolina"
    ETHANOL = "etanol"
    DIESEL = "diesel"
    ELECTRIC = "eletrico"
    FLEX = "flex"


class VehicleStatus(str, Enum):
    AVAILABLE = "disponivel"
    IN_ROUTE = "em_rota"
    IN_MAINTENANCE = "em_manutencao"
    INACTIVE = "inativo"


class DriverStatus(str, Enum):
    ACTIVE = "ativo"
    VACATION = "ferias"
    LEAVE = "afastado"
    TERMINATED = "desligado"


class DriverCategory(str, Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"
    E = "E"


CATEGORY_PERMISSIONS: dict[DriverCategory, frozenset[DriverCategory]] = {
    DriverCategory.A: frozenset({DriverCategory.A}),
    DriverCategory.B: frozenset({DriverCategory.B}),
    DriverCategory.C: frozenset({DriverCategory.B, DriverCategory.C}),
    DriverCategory.D: frozenset(
        {DriverCategory.B, DriverCategory.C, DriverCategory.D}
    ),
    DriverCategory.E: frozenset(DriverCategory),
}
