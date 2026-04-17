#!/usr/bin/env python3
"""
ETL para dados financeiros com suporte a Gemini.

Fluxo:
1. Extrai transacoes de CSV.
2. Limpa e cria features.
3. Consolida dataset para treino em JSONL.
4. Opcional: chama Gemini para gerar regras/modelo textual de IA.

Uso:
python etl_gemini_finance.py --input dados/transacoes.csv --output artifacts

Variaveis de ambiente:
- GEMINI_API_KEY: chave da API Gemini.
- GEMINI_MODEL: modelo (default: gemini-1.5-pro).
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests


@dataclass
class EtlConfig:
    input_path: Path
    output_dir: Path
    run_gemini: bool
    gemini_model: str


def load_csv(input_path: Path) -> pd.DataFrame:
    df = pd.read_csv(input_path)
    required = {
        "user_id",
        "account_id",
        "category_id",
        "transaction_description",
        "amount",
        "transaction_date",
        "transaction_type",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Colunas ausentes no CSV: {sorted(missing)}")
    return df


def transform(df: pd.DataFrame) -> pd.DataFrame:
    clean = df.copy()
    clean["transaction_date"] = pd.to_datetime(clean["transaction_date"], errors="coerce")
    clean = clean.dropna(subset=["transaction_date", "amount", "transaction_type"])

    clean["amount"] = pd.to_numeric(clean["amount"], errors="coerce")
    clean = clean.dropna(subset=["amount"])

    clean["abs_amount"] = clean["amount"].abs()
    clean["weekday"] = clean["transaction_date"].dt.day_name()
    clean["month"] = clean["transaction_date"].dt.to_period("M").astype(str)
    clean["is_expense"] = (clean["transaction_type"].str.upper() == "EXPENSE").astype(int)

    grouped = (
        clean.groupby(["user_id", "month"], as_index=False)
        .agg(
            total_amount=("amount", "sum"),
            avg_abs_amount=("abs_amount", "mean"),
            total_transactions=("amount", "count"),
            expense_count=("is_expense", "sum"),
        )
    )
    grouped["expense_ratio"] = grouped["expense_count"] / grouped["total_transactions"]

    return grouped


def build_training_jsonl(features: pd.DataFrame, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fp:
        for _, row in features.iterrows():
            payload = {
                "input": {
                    "user_id": int(row["user_id"]),
                    "month": row["month"],
                    "total_amount": float(row["total_amount"]),
                    "avg_abs_amount": float(row["avg_abs_amount"]),
                    "expense_ratio": float(row["expense_ratio"]),
                },
                "target": {
                    "risk_level": "HIGH" if row["expense_ratio"] > 0.7 else "LOW",
                },
            }
            fp.write(json.dumps(payload, ensure_ascii=True) + "\n")


def call_gemini(features: pd.DataFrame, model_name: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY nao definido no ambiente")

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model_name}:generateContent?key={api_key}"
    )

    sample = features.head(100).to_dict(orient="records")
    prompt = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Voce e um analista de risco financeiro. "
                            "Com base no dataset agregado abaixo, gere um modelo textual com regras de classificacao "
                            "de risco de gasto, incluindo limiares objetivos e explicacoes curtas em portugues. "
                            "Retorne JSON com campos: rules, alerts, recommendations. Dataset: "
                            + json.dumps(sample, ensure_ascii=True)
                        )
                    }
                ]
            }
        ]
    }

    response = requests.post(url, json=prompt, timeout=60)
    response.raise_for_status()
    data = response.json()

    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError("Gemini nao retornou candidatos")

    parts = candidates[0].get("content", {}).get("parts", [])
    text_parts = [p.get("text", "") for p in parts if "text" in p]
    result = "\n".join(text_parts).strip()
    if not result:
        raise RuntimeError("Gemini retornou resposta vazia")
    return result


def save_text(text: str, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(text, encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ETL financeiro com Gemini")
    parser.add_argument("--input", required=True, help="CSV de transacoes")
    parser.add_argument("--output", default="artifacts", help="Pasta de saida")
    parser.add_argument("--run-gemini", action="store_true", help="Aciona Gemini no final")
    parser.add_argument("--model", default=os.getenv("GEMINI_MODEL", "gemini-1.5-pro"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = EtlConfig(
        input_path=Path(args.input),
        output_dir=Path(args.output),
        run_gemini=args.run_gemini,
        gemini_model=args.model,
    )

    if not config.input_path.exists():
        raise FileNotFoundError(f"Arquivo nao encontrado: {config.input_path}")

    raw = load_csv(config.input_path)
    features = transform(raw)

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    csv_out = config.output_dir / f"features_{timestamp}.csv"
    jsonl_out = config.output_dir / f"training_{timestamp}.jsonl"

    config.output_dir.mkdir(parents=True, exist_ok=True)
    features.to_csv(csv_out, index=False)
    build_training_jsonl(features, jsonl_out)

    print(f"Features salvas em: {csv_out}")
    print(f"Dataset JSONL salvo em: {jsonl_out}")

    if config.run_gemini:
                result_text = call_gemini(features, config.gemini_model)
                rules_out = config.output_dir / f"gemini_rules_{timestamp}.json"
                save_text(result_text, rules_out)
                print(f"Regras Gemini salvas em: {rules_out}")


if __name__ == "__main__":
    main()
