import sqlite3


def criar_tabelas(conexao: sqlite3.Connection) -> None:
    conexao.executescript(
        """
        CREATE TABLE IF NOT EXISTS veiculos (
            placa TEXT PRIMARY KEY,
            marca_modelo TEXT NOT NULL,
            ano INTEGER NOT NULL,
            tipo_combustivel TEXT NOT NULL,
            capacidade_tanque_litros REAL NOT NULL,
            odometro_atual_km REAL NOT NULL,
            status TEXT NOT NULL,
            data_aquisicao TEXT NOT NULL,
            valor_aquisicao TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS motoristas (
            cpf TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            telefone TEXT NOT NULL,
            status TEXT NOT NULL,
            numero_cnh TEXT NOT NULL,
            categoria_cnh TEXT NOT NULL,
            validade_cnh TEXT NOT NULL,
            validade_toxicologico TEXT
        );

        CREATE TABLE IF NOT EXISTS movimentacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            placa_veiculo TEXT NOT NULL REFERENCES veiculos(placa),
            cpf_motorista TEXT NOT NULL REFERENCES motoristas(cpf),
            data_hora_saida TEXT NOT NULL,
            odometro_saida_km REAL NOT NULL,
            data_hora_retorno TEXT,
            odometro_retorno_km REAL,
            destino TEXT NOT NULL,
            observacoes TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS abastecimentos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            placa_veiculo TEXT NOT NULL REFERENCES veiculos(placa),
            cpf_motorista TEXT NOT NULL REFERENCES motoristas(cpf),
            data_hora_abastecimento TEXT NOT NULL,
            tipo_combustivel TEXT NOT NULL,
            litros REAL NOT NULL,
            valor_total TEXT NOT NULL,
            odometro_km REAL NOT NULL,
            tanque_cheio INTEGER NOT NULL
        );
        """
    )
