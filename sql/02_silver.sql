CREATE TABLE IF NOT EXISTS silver.rejeicoes_etl (
    rejeicao_id     BIGSERIAL PRIMARY KEY,
    camada_origem   TEXT NOT NULL,
    source_file     TEXT NOT NULL,
    motivo_rejeicao TEXT NOT NULL,
    registro_raw    JSONB NOT NULL,
    registrado_em   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS silver.lojas (
    loja_sk         SERIAL PRIMARY KEY,
    loja_codigo     TEXT NOT NULL UNIQUE,
    nome_loja       TEXT NOT NULL,
    cidade          TEXT NOT NULL,
    uf              CHAR(2) NOT NULL,
    formato         TEXT NOT NULL,
    atualizado_em   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS silver.produtos (
    produto_sk      SERIAL PRIMARY KEY,
    sku             TEXT NOT NULL UNIQUE,
    descricao       TEXT NOT NULL,
    categoria       TEXT NOT NULL,
    custo_unitario  NUMERIC(12, 2) NOT NULL CHECK (custo_unitario >= 0),
    preco_tabela    NUMERIC(12, 2) NOT NULL CHECK (preco_tabela >= 0),
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    atualizado_em   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS silver.vendas (
    venda_sk            BIGSERIAL PRIMARY KEY,
    cupom_id            TEXT NOT NULL,
    data_venda          DATE NOT NULL,
    loja_codigo         TEXT NOT NULL,
    sku                 TEXT NOT NULL,
    quantidade          NUMERIC(12, 3) NOT NULL CHECK (quantidade > 0),
    preco_unitario      NUMERIC(12, 2) NOT NULL CHECK (preco_unitario >= 0),
    desconto            NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (desconto >= 0),
    receita_liquida     NUMERIC(14, 2) GENERATED ALWAYS AS (
        (quantidade * preco_unitario) - desconto
    ) STORED,
    source_file         TEXT NOT NULL,
    processado_em       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_silver_vendas_item UNIQUE (cupom_id, sku, data_venda)
);

CREATE INDEX IF NOT EXISTS ix_silver_vendas_data_loja ON silver.vendas (data_venda, loja_codigo);
CREATE INDEX IF NOT EXISTS ix_silver_vendas_sku ON silver.vendas (sku);
