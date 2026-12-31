import sqlite3


def criar_tabelas(conexao: sqlite3.Connection) -> None:
    conexao.executescript(
        """
        CREATE TABLE IF NOT EXISTS vehicles (
            plate TEXT PRIMARY KEY,
            make_model TEXT NOT NULL,
            year INTEGER NOT NULL,
            fuel_type TEXT NOT NULL,
            tank_capacity_liters REAL NOT NULL,
            current_odometer_km REAL NOT NULL,
            status TEXT NOT NULL,
            acquisition_date TEXT NOT NULL,
            acquisition_value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS drivers (
            cpf TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            status TEXT NOT NULL,
            license_number TEXT NOT NULL,
            license_category TEXT NOT NULL,
            license_expiration TEXT NOT NULL,
            toxicology_expiration TEXT
        );

        CREATE TABLE IF NOT EXISTS movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_plate TEXT NOT NULL REFERENCES vehicles(plate),
            driver_cpf TEXT NOT NULL REFERENCES drivers(cpf),
            departed_at TEXT NOT NULL,
            departure_odometer_km REAL NOT NULL,
            returned_at TEXT,
            return_odometer_km REAL,
            destination TEXT NOT NULL,
            observations TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS fuelings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_plate TEXT NOT NULL REFERENCES vehicles(plate),
            driver_cpf TEXT NOT NULL REFERENCES drivers(cpf),
            occurred_at TEXT NOT NULL,
            fuel_type TEXT NOT NULL,
            liters REAL NOT NULL,
            total_value TEXT NOT NULL,
            odometer_km REAL NOT NULL,
            tank_full INTEGER NOT NULL
        );
        """
    )
