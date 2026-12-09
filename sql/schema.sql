-- Estrutura do banco da frota (SQLite)
-- O script analise/carregar_banco.py cria o arquivo frota.db a partir dos CSVs em dados/.

DROP TABLE IF EXISTS manutencoes;
DROP TABLE IF EXISTS combustivel;
DROP TABLE IF EXISTS veiculos;
DROP TABLE IF EXISTS fornecedores;

CREATE TABLE fornecedores (
    fornecedor_id TEXT PRIMARY KEY,
    nome          TEXT NOT NULL,
    cidade        TEXT NOT NULL
);

CREATE TABLE veiculos (
    veiculo_id     TEXT PRIMARY KEY,
    placa          TEXT NOT NULL UNIQUE,
    modelo         TEXT NOT NULL,
    categoria      TEXT NOT NULL,
    combustivel    TEXT NOT NULL CHECK (combustivel IN ('gasolina', 'diesel')),
    ano_fabricacao INTEGER NOT NULL,
    cliente        TEXT NOT NULL,
    segmento       TEXT NOT NULL,
    cidade         TEXT NOT NULL,
    km_inicial     INTEGER NOT NULL
);

CREATE TABLE manutencoes (
    manutencao_id  TEXT PRIMARY KEY,
    veiculo_id     TEXT NOT NULL REFERENCES veiculos (veiculo_id),
    fornecedor_id  TEXT NOT NULL REFERENCES fornecedores (fornecedor_id),
    tipo           TEXT NOT NULL CHECK (tipo IN ('preventiva', 'corretiva')),
    km_veiculo     INTEGER NOT NULL,
    data_abertura  TEXT NOT NULL,
    data_conclusao TEXT NOT NULL,
    horas_parado   REAL NOT NULL,
    sla_horas      INTEGER NOT NULL,          -- 24h preventiva, 48h corretiva
    dentro_sla     INTEGER NOT NULL CHECK (dentro_sla IN (0, 1)),
    custo_pecas    REAL NOT NULL,
    custo_mao_obra REAL NOT NULL,
    custo_total    REAL NOT NULL
);

CREATE TABLE combustivel (
    veiculo_id        TEXT NOT NULL REFERENCES veiculos (veiculo_id),
    mes               TEXT NOT NULL,           -- AAAA-MM
    km_rodados        INTEGER NOT NULL,
    litros            REAL NOT NULL,
    preco_litro       REAL NOT NULL,
    custo_combustivel REAL NOT NULL,
    PRIMARY KEY (veiculo_id, mes)
);

CREATE INDEX idx_manut_veiculo    ON manutencoes (veiculo_id);
CREATE INDEX idx_manut_fornecedor ON manutencoes (fornecedor_id);
CREATE INDEX idx_manut_abertura   ON manutencoes (data_abertura);
