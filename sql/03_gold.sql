CREATE TABLE IF NOT EXISTS gold.dim_tempo (
    data_sk         INTEGER PRIMARY KEY,
    data_completa   DATE NOT NULL UNIQUE,
    ano             SMALLINT NOT NULL,
    mes             SMALLINT NOT NULL,
    nome_mes        TEXT NOT NULL,
    dia_mes         SMALLINT NOT NULL,
    dia_semana      SMALLINT NOT NULL,
    fim_de_semana   BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_loja (
    loja_sk         INTEGER PRIMARY KEY,
    loja_codigo     TEXT NOT NULL UNIQUE,
    nome_loja       TEXT NOT NULL,
    cidade          TEXT NOT NULL,
    uf              CHAR(2) NOT NULL,
    formato         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.dim_produto (
    produto_sk      INTEGER PRIMARY KEY,
    sku             TEXT NOT NULL UNIQUE,
    descricao       TEXT NOT NULL,
    categoria       TEXT NOT NULL,
    custo_unitario  NUMERIC(12, 2) NOT NULL,
    preco_tabela    NUMERIC(12, 2) NOT NULL,
    ativo           BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS gold.fato_vendas (
    fato_venda_sk   BIGSERIAL PRIMARY KEY,
    data_sk         INTEGER NOT NULL REFERENCES gold.dim_tempo (data_sk),
    loja_sk         INTEGER NOT NULL REFERENCES gold.dim_loja (loja_sk),
    produto_sk      INTEGER NOT NULL REFERENCES gold.dim_produto (produto_sk),
    cupom_id        TEXT NOT NULL,
    quantidade      NUMERIC(12, 3) NOT NULL,
    receita_bruta   NUMERIC(14, 2) NOT NULL,
    desconto        NUMERIC(14, 2) NOT NULL,
    receita_liquida NUMERIC(14, 2) NOT NULL,
    custo_total     NUMERIC(14, 2) NOT NULL,
    margem_bruta    NUMERIC(14, 2) NOT NULL,
    CONSTRAINT uq_gold_fato_cupom_produto UNIQUE (cupom_id, produto_sk)
);

CREATE OR REPLACE VIEW gold.vw_kpi_diario_loja AS
SELECT
    t.data_completa,
    l.loja_codigo,
    l.nome_loja,
    COUNT(DISTINCT f.cupom_id) AS cupons,
    SUM(f.receita_liquida) AS receita_liquida,
    SUM(f.margem_bruta) AS margem_bruta,
    CASE
        WHEN COUNT(DISTINCT f.cupom_id) = 0 THEN 0
        ELSE ROUND(SUM(f.receita_liquida) / COUNT(DISTINCT f.cupom_id), 2)
    END AS ticket_medio
FROM gold.fato_vendas f
JOIN gold.dim_tempo t ON t.data_sk = f.data_sk
JOIN gold.dim_loja  l ON l.loja_sk = f.loja_sk
GROUP BY t.data_completa, l.loja_codigo, l.nome_loja;
