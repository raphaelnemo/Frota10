from datetime import datetime
from decimal import Decimal

from gestao_frotas.domain.enums import DriverCategory, FuelType, VehicleStatus
from gestao_frotas.domain.fueling import Abastecimento
from gestao_frotas.domain.movement import Movimentacao
from gestao_frotas.repositories.fleet_repository import FleetRepository


class FleetService:
    """Valida regras de movimentação e abastecimento antes de persistir."""

    def __init__(self, repository: FleetRepository) -> None:
        self.repository = repository

    def start_movement(
        self,
        movement: Movimentacao,
        categoria_exigida: DriverCategory = DriverCategory.B,
    ) -> Movimentacao:
        vehicle = self.repository.get_vehicle(movement.vehicle_plate)
        if vehicle is None:
            raise ValueError(f"Veículo não encontrado: {movement.vehicle_plate}")
        if vehicle.status is not VehicleStatus.AVAILABLE:
            raise ValueError(
                "Veículo indisponível: precisa estar disponível para sair."
            )
        if movement.departure_odometer_km < vehicle.current_odometer_km:
            raise ValueError("Odômetro de saída menor que o último registro.")

        driver = self.repository.get_driver(movement.driver_cpf)
        if driver is None:
            raise ValueError(f"Motorista não encontrado: {movement.driver_cpf}")
        if not driver.pode_dirigir(categoria_exigida, movement.departed_at.date()):
            raise ValueError(
                "Motorista não pode ser escalado: CNH vencida, status inativo "
                "ou categoria incompatível."
            )
        if movement.returned_at is not None or movement.return_odometer_km is not None:
            raise ValueError("Uma nova movimentação não pode ter dados de retorno.")
        return self.repository.save_departure(movement)

    def finish_movement(
        self,
        movement_id: int,
        returned_at: datetime,
        return_odometer_km: float,
    ) -> Movimentacao:
        movement = self.repository.get_movement(movement_id)
        if movement is None:
            raise ValueError(f"Movimentação não encontrada: {movement_id}")
        if movement.returned_at is not None:
            raise ValueError("Movimentação já encerrada.")
        if returned_at < movement.departed_at:
            raise ValueError("A data/hora de retorno não pode anteceder a saída.")
        vehicle = self.repository.get_vehicle(movement.vehicle_plate)
        if vehicle is None:
            raise ValueError(f"Veículo não encontrado: {movement.vehicle_plate}")
        if return_odometer_km < vehicle.current_odometer_km:
            raise ValueError("Odômetro de retorno menor que o último registro.")
        return self.repository.finish_movement(
            movement_id, returned_at, return_odometer_km
        )

    def record_fueling(self, fueling: Abastecimento) -> Abastecimento:
        vehicle = self.repository.get_vehicle(fueling.vehicle_plate)
        if vehicle is None:
            raise ValueError(f"Veículo não encontrado: {fueling.vehicle_plate}")
        if self.repository.get_driver(fueling.driver_cpf) is None:
            raise ValueError(f"Motorista não encontrado: {fueling.driver_cpf}")
        if fueling.odometer_km < vehicle.current_odometer_km:
            raise ValueError("Odômetro do abastecimento menor que o último registro.")
        if fueling.liters <= 0:
            raise ValueError("A quantidade abastecida deve ser maior que zero.")
        if fueling.total_value < Decimal("0"):
            raise ValueError("O valor total não pode ser negativo.")
        if fueling.fuel_type is not vehicle.fuel_type and vehicle.fuel_type is not FuelType.FLEX:
            raise ValueError("Combustível incompatível com o veículo.")
        return self.repository.add_fueling(fueling)
