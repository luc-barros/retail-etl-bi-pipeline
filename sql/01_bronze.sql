CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE IF NOT EXISTS bronze.raw_vendas (
    ingestion_id        BIGSERIAL PRIMARY KEY,
    source_file         TEXT NOT NULL,
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    cupom_id            TEXT,
    data_venda_raw      TEXT,
    loja_codigo_raw     TEXT,
    sku_raw             TEXT,
    quantidade_raw      TEXT,
    preco_unitario_raw  TEXT,
    desconto_raw        TEXT,
    payload_json        JSONB
);

CREATE TABLE IF NOT EXISTS bronze.raw_produtos (
    ingestion_id        BIGSERIAL PRIMARY KEY,
    source_file         TEXT NOT NULL,
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    sku_raw             TEXT,
    descricao_raw       TEXT,
    categoria_raw       TEXT,
    custo_unitario_raw  TEXT,
    preco_tabela_raw    TEXT,
    ativo_raw           TEXT
);

CREATE TABLE IF NOT EXISTS bronze.raw_lojas (
    ingestion_id        BIGSERIAL PRIMARY KEY,
    source_file         TEXT NOT NULL,
    ingested_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    loja_codigo_raw     TEXT,
    nome_loja_raw       TEXT,
    cidade_raw          TEXT,
    uf_raw              TEXT,
    formato_raw         TEXT
);

CREATE INDEX IF NOT EXISTS ix_bronze_vendas_cupom ON bronze.raw_vendas (cupom_id);
CREATE INDEX IF NOT EXISTS ix_bronze_produtos_sku ON bronze.raw_produtos (sku_raw);
