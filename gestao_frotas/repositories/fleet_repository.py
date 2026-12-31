import sqlite3
from datetime import date, datetime
from decimal import Decimal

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


class FleetRepository:
    """Converte entidades para linhas SQLite e linhas de volta para entidades."""

    def __init__(self, conexao: sqlite3.Connection) -> None:
        self.conexao = conexao

    def add_vehicle(self, vehicle: Veiculo) -> None:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO vehicles VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        vehicle.plate,
                        vehicle.make_model,
                        vehicle.year,
                        vehicle.fuel_type.value,
                        vehicle.tank_capacity_liters,
                        vehicle.current_odometer_km,
                        vehicle.status.value,
                        vehicle.acquisition_date.isoformat(),
                        str(vehicle.acquisition_value),
                    ),
                )
        except sqlite3.IntegrityError as erro:
            if "vehicles.plate" in str(erro):
                raise ValueError(f"Placa já cadastrada: {vehicle.plate}") from erro
            raise

    def add_driver(self, driver: Motorista) -> None:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO drivers VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        driver.cpf,
                        driver.name,
                        driver.phone,
                        driver.status.value,
                        driver.license_number,
                        driver.license_category.value,
                        driver.license_expiration.isoformat(),
                        (
                            driver.toxicology_expiration.isoformat()
                            if driver.toxicology_expiration
                            else None
                        ),
                    ),
                )
        except sqlite3.IntegrityError as erro:
            if "drivers.cpf" in str(erro):
                raise ValueError(f"CPF já cadastrado: {driver.cpf}") from erro
            raise

    def get_vehicle(self, plate: str) -> Veiculo | None:
        row = self.conexao.execute(
            "SELECT * FROM vehicles WHERE plate = ?", (plate,)
        ).fetchone()
        if row is None:
            return None
        return Veiculo(
            plate=row["plate"],
            make_model=row["make_model"],
            year=row["year"],
            fuel_type=FuelType(row["fuel_type"]),
            tank_capacity_liters=row["tank_capacity_liters"],
            current_odometer_km=row["current_odometer_km"],
            status=VehicleStatus(row["status"]),
            acquisition_date=date.fromisoformat(row["acquisition_date"]),
            acquisition_value=Decimal(row["acquisition_value"]),
        )

    def get_driver(self, cpf: str) -> Motorista | None:
        row = self.conexao.execute(
            "SELECT * FROM drivers WHERE cpf = ?", (cpf,)
        ).fetchone()
        if row is None:
            return None
        return Motorista(
            name=row["name"],
            cpf=row["cpf"],
            phone=row["phone"],
            status=DriverStatus(row["status"]),
            license_number=row["license_number"],
            license_category=DriverCategory(row["license_category"]),
            license_expiration=date.fromisoformat(row["license_expiration"]),
            toxicology_expiration=(
                date.fromisoformat(row["toxicology_expiration"])
                if row["toxicology_expiration"]
                else None
            ),
        )

    def save_departure(self, movement: Movimentacao) -> Movimentacao:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO movements
                    (vehicle_plate, driver_cpf, departed_at,
                     departure_odometer_km, returned_at, return_odometer_km,
                     destination, observations)
                    VALUES (?, ?, ?, ?, NULL, NULL, ?, ?)""",
                    (
                        movement.vehicle_plate,
                        movement.driver_cpf,
                        movement.departed_at.isoformat(),
                        movement.departure_odometer_km,
                        movement.destination,
                        movement.observations,
                    ),
                )
                movement_id = self.conexao.execute(
                    "SELECT last_insert_rowid()"
                ).fetchone()[0]
                self.conexao.execute(
                    """UPDATE vehicles
                    SET status = ?, current_odometer_km = ?
                    WHERE plate = ?""",
                    (
                        VehicleStatus.IN_ROUTE.value,
                        movement.departure_odometer_km,
                        movement.vehicle_plate,
                    ),
                )
        except sqlite3.IntegrityError as erro:
            raise ValueError(f"Não foi possível registrar a saída: {erro}") from erro
        movement.id = int(movement_id)
        return movement

    def get_movement(self, movement_id: int) -> Movimentacao | None:
        row = self.conexao.execute(
            "SELECT * FROM movements WHERE id = ?", (movement_id,)
        ).fetchone()
        return self._movement_from_row(row) if row is not None else None

    def finish_movement(
        self,
        movement_id: int,
        returned_at: datetime,
        return_odometer_km: float,
    ) -> Movimentacao:
        with self.conexao:
            self.conexao.execute(
                """UPDATE movements
                SET returned_at = ?, return_odometer_km = ?
                WHERE id = ? AND returned_at IS NULL""",
                (
                    returned_at.isoformat(),
                    return_odometer_km,
                    movement_id,
                ),
            )
            if self.conexao.execute("SELECT changes()").fetchone()[0] != 1:
                raise ValueError("Movimentação inexistente ou já encerrada.")
            row = self.conexao.execute(
                "SELECT vehicle_plate FROM movements WHERE id = ?", (movement_id,)
            ).fetchone()
            self.conexao.execute(
                """UPDATE vehicles
                SET status = ?, current_odometer_km = ?
                WHERE plate = ?""",
                (
                    VehicleStatus.AVAILABLE.value,
                    return_odometer_km,
                    row["vehicle_plate"],
                ),
            )
        movement = self.get_movement(movement_id)
        if movement is None:
            raise RuntimeError("Movimentação desapareceu após o encerramento.")
        return movement

    def add_fueling(self, fueling: Abastecimento) -> Abastecimento:
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO fuelings
                    (vehicle_plate, driver_cpf, occurred_at, fuel_type, liters,
                     total_value, odometer_km, tank_full)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        fueling.vehicle_plate,
                        fueling.driver_cpf,
                        fueling.occurred_at.isoformat(),
                        fueling.fuel_type.value,
                        fueling.liters,
                        str(fueling.total_value),
                        fueling.odometer_km,
                        int(fueling.tank_full),
                    ),
                )
                fueling_id = self.conexao.execute(
                    "SELECT last_insert_rowid()"
                ).fetchone()[0]
                self.conexao.execute(
                    "UPDATE vehicles SET current_odometer_km = ? WHERE plate = ?",
                    (fueling.odometer_km, fueling.vehicle_plate),
                )
        except sqlite3.IntegrityError as erro:
            raise ValueError(f"Não foi possível registrar o abastecimento: {erro}") from erro
        fueling.id = int(fueling_id)
        return fueling

    def list_fuelings(self, plate: str) -> list[Abastecimento]:
        rows = self.conexao.execute(
            """SELECT * FROM fuelings WHERE vehicle_plate = ?
            ORDER BY occurred_at, id""",
            (plate,),
        ).fetchall()
        return [
            Abastecimento(
                id=row["id"],
                vehicle_plate=row["vehicle_plate"],
                driver_cpf=row["driver_cpf"],
                occurred_at=datetime.fromisoformat(row["occurred_at"]),
                fuel_type=FuelType(row["fuel_type"]),
                liters=row["liters"],
                total_value=Decimal(row["total_value"]),
                odometer_km=row["odometer_km"],
                tank_full=bool(row["tank_full"]),
            )
            for row in rows
        ]

    def list_movements(self, plate: str | None = None) -> list[Movimentacao]:
        if plate is None:
            rows = self.conexao.execute(
                "SELECT * FROM movements ORDER BY departed_at, id"
            ).fetchall()
        else:
            rows = self.conexao.execute(
                """SELECT * FROM movements WHERE vehicle_plate = ?
                ORDER BY departed_at, id""",
                (plate,),
            ).fetchall()
        return [self._movement_from_row(row) for row in rows]

    def list_drivers(self) -> list[Motorista]:
        rows = self.conexao.execute("SELECT cpf FROM drivers ORDER BY name").fetchall()
        drivers = [self.get_driver(row["cpf"]) for row in rows]
        return [driver for driver in drivers if driver is not None]

    @staticmethod
    def _movement_from_row(row: sqlite3.Row) -> Movimentacao:
        return Movimentacao(
            id=row["id"],
            vehicle_plate=row["vehicle_plate"],
            driver_cpf=row["driver_cpf"],
            departed_at=datetime.fromisoformat(row["departed_at"]),
            departure_odometer_km=row["departure_odometer_km"],
            returned_at=(
                datetime.fromisoformat(row["returned_at"])
                if row["returned_at"]
                else None
            ),
            return_odometer_km=row["return_odometer_km"],
            destination=row["destination"],
            observations=row["observations"],
        )
