from __future__ import annotations

import csv
import json
import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import psycopg
from dotenv import load_dotenv


def get_conn_info() -> dict[str, str | int]:
    load_dotenv()
    return {
        "host": os.getenv("POSTGRES_HOST", "localhost"),
        "port": int(os.getenv("POSTGRES_PORT", "5432")),
        "dbname": os.getenv("POSTGRES_DB", "retail_dw"),
        "user": os.getenv("POSTGRES_USER", "retail_user"),
        "password": os.getenv("POSTGRES_PASSWORD", "retail_pass_dev"),
    }


def parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    cleaned = raw.strip().replace(",", ".")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def parse_date(raw: str | None) -> date | None:
    if raw is None:
        return None
    cleaned = raw.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def parse_bool(raw: str | None) -> bool:
    if raw is None:
        return False
    return raw.strip().lower() in {"1", "true", "t", "sim", "yes", "y"}


def ingest_bronze(conn: psycopg.Connection, data_dir: Path) -> dict[str, int]:
    counts = {"lojas": 0, "produtos": 0, "vendas": 0}

    with conn.cursor() as cur:
        with (data_dir / "lojas.csv").open("r", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                cur.execute(
                    """
                    INSERT INTO bronze.raw_lojas (
                        source_file, loja_codigo_raw, nome_loja_raw, cidade_raw, uf_raw, formato_raw
                    ) VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        "lojas.csv",
                        row.get("loja_codigo"),
                        row.get("nome_loja"),
                        row.get("cidade"),
                        row.get("uf"),
                        row.get("formato"),
                    ),
                )
                counts["lojas"] += 1

        with (data_dir / "produtos.csv").open("r", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                cur.execute(
                    """
                    INSERT INTO bronze.raw_produtos (
                        source_file, sku_raw, descricao_raw, categoria_raw,
                        custo_unitario_raw, preco_tabela_raw, ativo_raw
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        "produtos.csv",
                        row.get("sku"),
                        row.get("descricao"),
                        row.get("categoria"),
                        row.get("custo_unitario"),
                        row.get("preco_tabela"),
                        row.get("ativo"),
                    ),
                )
                counts["produtos"] += 1

        with (data_dir / "vendas.csv").open("r", newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                cur.execute(
                    """
                    INSERT INTO bronze.raw_vendas (
                        source_file, cupom_id, data_venda_raw, loja_codigo_raw,
                        sku_raw, quantidade_raw, preco_unitario_raw, desconto_raw, payload_json
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                    """,
                    (
                        "vendas.csv",
                        row.get("cupom_id"),
                        row.get("data_venda"),
                        row.get("loja_codigo"),
                        row.get("sku"),
                        row.get("quantidade"),
                        row.get("preco_unitario"),
                        row.get("desconto"),
                        json.dumps(row, ensure_ascii=False),
                    ),
                )
                counts["vendas"] += 1

    conn.commit()
    return counts


def transform_silver_and_gold(conn: psycopg.Connection) -> dict[str, int]:
    stats = {"silver_vendas_ok": 0, "rejeicoes": 0, "gold_fato": 0}

    with conn.cursor() as cur:
        # 1. Silver Lojas
        cur.execute(
            """
            INSERT INTO silver.lojas (loja_codigo, nome_loja, cidade, uf, formato)
            SELECT DISTINCT
                UPPER(TRIM(loja_codigo_raw)),
                TRIM(nome_loja_raw),
                TRIM(cidade_raw),
                UPPER(TRIM(uf_raw))::CHAR(2),
                TRIM(formato_raw)
            FROM bronze.raw_lojas
            WHERE loja_codigo_raw IS NOT NULL
            ON CONFLICT (loja_codigo) DO UPDATE SET
                nome_loja = EXCLUDED.nome_loja,
                cidade = EXCLUDED.cidade,
                uf = EXCLUDED.uf,
                formato = EXCLUDED.formato,
                atualizado_em = NOW()
            """
        )

        # 2. Silver Produtos
        cur.execute("SELECT sku_raw, descricao_raw, categoria_raw, custo_unitario_raw, preco_tabela_raw, ativo_raw FROM bronze.raw_produtos")
        for sku_raw, desc_raw, cat_raw, custo_raw, preco_raw, ativo_raw in cur.fetchall():
            sku = (sku_raw or "").strip().upper()
            custo = parse_decimal(custo_raw)
            preco = parse_decimal(preco_raw)
            if not sku or custo is None or preco is None or custo < 0 or preco < 0:
                cur.execute(
                    """
                    INSERT INTO silver.rejeicoes_etl (camada_origem, source_file, motivo_rejeicao, registro_raw)
                    VALUES ('bronze.raw_produtos', 'produtos.csv', 'PRODUTO_INVALIDO', %s::jsonb)
                    """,
                    (json.dumps({"sku": sku_raw, "custo": custo_raw, "preco": preco_raw}),),
                )
                stats["rejeicoes"] += 1
                continue

            cur.execute(
                """
                INSERT INTO silver.produtos (sku, descricao, categoria, custo_unitario, preco_tabela, ativo)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (sku) DO UPDATE SET
                    descricao = EXCLUDED.descricao,
                    categoria = EXCLUDED.categoria,
                    custo_unitario = EXCLUDED.custo_unitario,
                    preco_tabela = EXCLUDED.preco_tabela,
                    ativo = EXCLUDED.ativo,
                    atualizado_em = NOW()
                """,
                (
                    sku,
                    (desc_raw or "").strip(),
                    (cat_raw or "").strip(),
                    custo,
                    preco,
                    parse_bool(ativo_raw),
                ),
            )

        # 3. Silver Vendas (com quarentena e deduplicação)
        cur.execute(
            """
            SELECT ingestion_id, source_file, cupom_id, data_venda_raw, loja_codigo_raw,
                   sku_raw, quantidade_raw, preco_unitario_raw, desconto_raw, payload_json
            FROM bronze.raw_vendas
            ORDER BY ingestion_id
            """
        )
        rows = cur.fetchall()
        seen_keys: set[tuple[str, str, date]] = set()

        for ing_id, src, cupom, dt_raw, loja_raw, sku_raw, qtd_raw, preco_raw, desc_raw, payload in rows:
            cupom_clean = (cupom or "").strip()
            loja_clean = (loja_raw or "").strip().upper()
            sku_clean = (sku_raw or "").strip().upper()
            dt_clean = parse_date(dt_raw)
            qtd_clean = parse_decimal(qtd_raw)
            preco_clean = parse_decimal(preco_raw)
            desc_clean = parse_decimal(desc_raw)

            motivo = None
            if not cupom_clean or not loja_clean or not sku_clean:
                motivo = "CHAVE_AUSENTE"
            elif dt_clean is None:
                motivo = "DATA_INVALIDA"
            elif qtd_clean is None or qtd_clean <= 0:
                motivo = "QUANTIDADE_INVALIDA"
            elif preco_clean is None or preco_clean < 0:
                motivo = "PRECO_INVALIDO"
            elif desc_clean is None or desc_clean < 0:
                motivo = "DESCONTO_INVALIDO"

            if motivo is not None:
                cur.execute(
                    """
                    INSERT INTO silver.rejeicoes_etl (camada_origem, source_file, motivo_rejeicao, registro_raw)
                    VALUES ('bronze.raw_vendas', %s, %s, %s::jsonb)
                    """,
                    (src, motivo, json.dumps(payload or {"ingestion_id": ing_id}, ensure_ascii=False)),
                )
                stats["rejeicoes"] += 1
                continue

            chave = (cupom_clean, sku_clean, dt_clean)
            if chave in seen_keys:
                cur.execute(
                    """
                    INSERT INTO silver.rejeicoes_etl (camada_origem, source_file, motivo_rejeicao, registro_raw)
                    VALUES ('bronze.raw_vendas', %s, 'DUPLICATA_LOTE', %s::jsonb)
                    """,
                    (src, json.dumps(payload or {"ingestion_id": ing_id}, ensure_ascii=False)),
                )
                stats["rejeicoes"] += 1
                continue
            seen_keys.add(chave)

            cur.execute(
                """
                INSERT INTO silver.vendas (
                    cupom_id, data_venda, loja_codigo, sku,
                    quantidade, preco_unitario, desconto, source_file
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (cupom_id, sku, data_venda) DO NOTHING
                """,
                (cupom_clean, dt_clean, loja_clean, sku_clean, qtd_clean, preco_clean, desc_clean, src),
            )
            stats["silver_vendas_ok"] += cur.rowcount

        # 4. Gold Dimensões
        cur.execute(
            """
            INSERT INTO gold.dim_loja (loja_sk, loja_codigo, nome_loja, cidade, uf, formato)
            SELECT loja_sk, loja_codigo, nome_loja, cidade, uf, formato
            FROM silver.lojas
            ON CONFLICT (loja_codigo) DO UPDATE SET
                nome_loja = EXCLUDED.nome_loja,
                cidade = EXCLUDED.cidade,
                uf = EXCLUDED.uf,
                formato = EXCLUDED.formato
            """
        )

        cur.execute(
            """
            INSERT INTO gold.dim_produto (produto_sk, sku, descricao, categoria, custo_unitario, preco_tabela, ativo)
            SELECT produto_sk, sku, descricao, categoria, custo_unitario, preco_tabela, ativo
            FROM silver.produtos
            ON CONFLICT (sku) DO UPDATE SET
                descricao = EXCLUDED.descricao,
                categoria = EXCLUDED.categoria,
                custo_unitario = EXCLUDED.custo_unitario,
                preco_tabela = EXCLUDED.preco_tabela,
                ativo = EXCLUDED.ativo
            """
        )

        cur.execute(
            """
            INSERT INTO gold.dim_tempo (data_sk, data_completa, ano, mes, nome_mes, dia_mes, dia_semana, fim_de_semana)
            SELECT DISTINCT
                TO_CHAR(data_venda, 'YYYYMMDD')::INTEGER,
                data_venda,
                EXTRACT(YEAR FROM data_venda)::SMALLINT,
                EXTRACT(MONTH FROM data_venda)::SMALLINT,
                TRIM(TO_CHAR(data_venda, 'TMMonth')),
                EXTRACT(DAY FROM data_venda)::SMALLINT,
                EXTRACT(ISODOW FROM data_venda)::SMALLINT,
                EXTRACT(ISODOW FROM data_venda) IN (6, 7)
            FROM silver.vendas
            ON CONFLICT (data_sk) DO NOTHING
            """
        )

        # 5. Gold Fato Vendas
        cur.execute(
            """
            INSERT INTO gold.fato_vendas (
                data_sk, loja_sk, produto_sk, cupom_id,
                quantidade, receita_bruta, desconto, receita_liquida, custo_total, margem_bruta
            )
            SELECT
                TO_CHAR(v.data_venda, 'YYYYMMDD')::INTEGER AS data_sk,
                dl.loja_sk,
                dp.produto_sk,
                v.cupom_id,
                v.quantidade,
                ROUND(v.quantidade * v.preco_unitario, 2) AS receita_bruta,
                v.desconto,
                v.receita_liquida,
                ROUND(v.quantidade * dp.custo_unitario, 2) AS custo_total,
                ROUND(v.receita_liquida - (v.quantidade * dp.custo_unitario), 2) AS margem_bruta
            FROM silver.vendas v
            JOIN gold.dim_loja dl ON dl.loja_codigo = v.loja_codigo
            JOIN gold.dim_produto dp ON dp.sku = v.sku
            ON CONFLICT (cupom_id, produto_sk) DO NOTHING
            """
        )
        stats["gold_fato"] = cur.rowcount

    conn.commit()
    return stats


def main() -> None:
    conn_info = get_conn_info()
    data_dir = Path("data/sample")

    with psycopg.connect(**conn_info) as conn:
        bronze_counts = ingest_bronze(conn, data_dir)
        etl_stats = transform_silver_and_gold(conn)

    print("Bronze carregado:", bronze_counts)
    print("Silver/Gold stats:", etl_stats)


if __name__ == "__main__":
    main()
