from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path


def generate_sample_data(output_dir: Path, seed: int = 42, num_vendas: int = 250) -> None:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    lojas = [
        ("L001", "Loja Centro", "Campinas", "SP", "Supermercado"),
        ("L002", "Loja Cambui", "Campinas", "SP", "Mercado"),
        ("L003", "Loja Barão", "Campinas", "SP", "Hiper"),
        ("L004", "Loja Norte", "Valinhos", "SP", "Supermercado"),
    ]
    with (output_dir / "lojas.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["loja_codigo", "nome_loja", "cidade", "uf", "formato"])
        writer.writerows(lojas)

    produtos = [
        ("SKU001", "Arroz Tipo 1 5kg", "Mercearia", "21.50", "27.90", "true"),
        ("SKU002", "Feijão Carioca 1kg", "Mercearia", "6.20", "8.99", "true"),
        ("SKU003", "Leite Integral 1L", "Laticínios", "3.40", "4.89", "true"),
        ("SKU004", "Café Torrado 500g", "Bebidas", "14.80", "21.50", "true"),
        ("SKU005", "Detergente Neutro", "Limpeza", "1.50", "2.79", "false"),
        ("SKU006", "Sabão em Pó 1kg", "Limpeza", "9.90", "14.50", "true"),
    ]
    with (output_dir / "produtos.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["sku", "descricao", "categoria", "custo_unitario", "preco_tabela", "ativo"])
        writer.writerows(produtos)

    base_date = date(2026, 12, 1)
    linhas_vendas: list[list[str]] = []
    preco_map = {p[0]: float(p[4]) for p in produtos}

    for i in range(1, num_vendas + 1):
        cupom = f"CP{i:06d}"
        dt = (base_date + timedelta(days=rng.randint(0, 19))).isoformat()
        loja = rng.choice(lojas)[0]
        sku = rng.choice(produtos)[0]
        qtd = round(rng.uniform(1, 5), 3)
        preco = preco_map[sku]
        desconto = round(rng.choice([0.0, 0.0, 0.5, 1.0]), 2)
        linhas_vendas.append([cupom, dt, loja, sku, f"{qtd:.3f}", f"{preco:.2f}", f"{desconto:.2f}"])

    # Sujeira controlada para testar ingestão, deduplicação e rejeições
    linhas_vendas.append(linhas_vendas[0].copy())  # duplicata exata
    linhas_vendas.append(["CP999991", "2026-99-99", "L001", "SKU001", "1.000", "27.90", "0.00"])  # data inválida
    linhas_vendas.append(["CP999992", "2026-12-10", "L002", "SKU003", "-2.000", "4.89", "0.00"])  # qtd negativa
    linhas_vendas.append(["CP999993", "2026-12-11", "L003", "SKU004", "1.000", "21.50", "-1.50"])  # desconto inválido
    linhas_vendas.append(["CP999994", "2026-12-12", " L001 ", "sku002", "2,000", "8,99", "0.00"])  # formatação suja

    rng.shuffle(linhas_vendas)

    with (output_dir / "vendas.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["cupom_id", "data_venda", "loja_codigo", "sku", "quantidade", "preco_unitario", "desconto"])
        writer.writerows(linhas_vendas)


if __name__ == "__main__":
    generate_sample_data(Path("data/sample"))
    print("Arquivos sintéticos gerados em data/sample/")
