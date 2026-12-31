from dataclasses import dataclass
from datetime import date

from gestao_frotas.domain.enums import (
    CATEGORY_PERMISSIONS,
    DriverCategory,
    DriverStatus,
)


@dataclass
class Motorista:
    name: str
    cpf: str
    phone: str
    status: DriverStatus
    license_number: str
    license_category: DriverCategory
    license_expiration: date
    toxicology_expiration: date | None = None

    def cnh_valida(self, hoje: date | None = None) -> bool:
        data_atual = hoje if hoje is not None else date.today()
        return self.license_expiration >= data_atual

    def dias_para_vencer_cnh(self, hoje: date | None = None) -> int:
        data_atual = hoje if hoje is not None else date.today()
        return (self.license_expiration - data_atual).days

    def pode_dirigir(
        self,
        categoria_exigida: DriverCategory,
        hoje: date | None = None,
    ) -> bool:
        return (
            self.status is DriverStatus.ACTIVE
            and self.cnh_valida(hoje)
            and categoria_exigida
            in CATEGORY_PERMISSIONS[self.license_category]
        )

