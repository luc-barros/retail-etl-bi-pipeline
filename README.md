# retail-etl-bi-pipeline

Pipeline ETL local e reproduzível de varejo com arquitetura **Medalhão** (Bronze, Silver e Gold) sobre **PostgreSQL 16** em Docker, usando **Python** (`psycopg` v3 e `python-dotenv`) e **pytest**.

## Arquitetura
- **Bronze (`sql/01_bronze.sql`)**: ingestão bruta (`TEXT` + `JSONB`) com metadados de origem (`source_file`, `ingested_at`).
- **Silver (`sql/02_silver.sql`)**: tipagem, deduplicação, restrições de integridade e quarentena de registos inválidos em `silver.rejeicoes_etl`.
- **Gold (`sql/03_gold.sql`)**: *Star Schema* (`dim_tempo`, `dim_loja`, `dim_produto`, `fato_vendas`) e vista `gold.vw_kpi_diario_loja`.

## Como executar
1. Copie `.env.example` para `.env` e ajuste credenciais locais se necessário.
2. Suba o banco: `docker compose up -d`
3. Crie e ative o ambiente virtual: `python3 -m venv .venv && source .venv/bin/activate`
4. Instale dependências: `pip install "psycopg[binary]" python-dotenv pytest`
5. Gere amostras: `python3 src/generate_data.py`
6. Execute o ETL: `python3 src/ingest.py`
7. Rode os testes: `pytest -q`
