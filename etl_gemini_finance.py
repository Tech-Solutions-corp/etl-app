#!/usr/bin/env python3
"""
ETL para dados financeiros com suporte a Gemini e banco de dados.

Fluxo:
1. Extrai transacoes de CSV.
2. Limpa e valida campos obrigatorios.
3. Busca user_id e account_id pelo email do usuario ETL.
4. Insere no banco de dados (tabela transactions) com transacoes ACID.
5. Opcional: chama Gemini para gerar regras/modelo textual de IA.

Uso:
python etl_gemini_finance.py --input dados/transacoes.csv \\
    --db-host localhost --db-user root --db-password senha --db-name finance

Variaveis de ambiente:
- GEMINI_API_KEY: chave da API Gemini.
- GEMINI_MODEL: modelo (default: gemini-1.5-pro).
- DB_HOST, DB_USER, DB_PASSWORD, DB_NAME: credenciais do banco (override de CLI).
- ETL_USER_EMAIL: email do usuario ETL para busca de user_id e account_id.  # [ALTERADO]
"""

from __future__ import annotations

import argparse
import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import mysql.connector
import pandas as pd
import requests
from dotenv import load_dotenv
from mysql.connector import Error as MysqlError


@dataclass
class DatabaseConfig:
    host: str
    user: str
    password: str
    database: str
    port: int = 3306


@dataclass
class EtlConfig:
    input_path: Path
    run_gemini: bool
    gemini_model: str
    etl_user_email: str           # [ALTERADO] substitui user_id e account_id como input externo
    db_config: Optional[DatabaseConfig] = None
    # user_id e account_id são resolvidos em runtime via email, não mais recebidos externamente


class DatabaseManager:
    """Gerenciador de conexao e operacoes com banco de dados."""

    def __init__(self, config: DatabaseConfig):
        self.config = config
        self.connection = None

    def connect(self) -> None:
        try:
            self.connection = mysql.connector.connect(
                host=self.config.host,
                user=self.config.user,
                password=self.config.password,
                database=self.config.database,
                port=self.config.port,
                autocommit=False,
            )
            print(f"✓ Conectado ao banco: {self.config.database}@{self.config.host}")
        except MysqlError as e:
            raise RuntimeError(f"Erro ao conectar ao BD: {e}") from e

    def disconnect(self) -> None:
        if self.connection:
            self.connection.close()
            print("✓ Desconectado do banco")

    def get_user_and_account_by_email(self, email: str) -> tuple[int, int]:
        if self.connection is None:
            raise RuntimeError("Nao conectado ao banco de dados")

        cursor = self.connection.cursor()

        query = """
        SELECT a.id, a.user_id
        FROM accounts a
        JOIN users u ON a.user_id = u.id
        WHERE u.email = %s
        """

        try:
            cursor.execute(query, (email,))
            result = cursor.fetchone()

            if not result:
                raise ValueError(f"Nenhum usuario encontrado com email: {email}")

            account_id, user_id = result
            print(f"✓ Usuario encontrado: user_id={user_id}, account_id={account_id}")
            return user_id, account_id

        except ValueError as e:
            raise e
        except Exception as e:
            raise RuntimeError(f"Erro ao buscar usuario por email: {e}") from e
        finally:
            cursor.close()
            self.connection.commit()  # encerra a transação implícita do SELECT

    def get_or_insert_category(self, name: str, user_id: int, category_type: str = 'EXPENSE') -> int:
        if self.connection is None:
            raise RuntimeError("Nao conectado ao banco de dados")

        cursor = self.connection.cursor()

        # First, try to select existing category
        select_query = """
        SELECT id FROM categories
        WHERE user_id = %s AND name = %s AND type = %s
        """
        cursor.execute(select_query, (user_id, name, category_type))
        result = cursor.fetchone()

        if result:
            category_id = result[0]
        else:
            # Insert new category
            insert_query = """
            INSERT INTO categories (user_id, name, type)
            VALUES (%s, %s, %s)
            """
            cursor.execute(insert_query, (user_id, name, category_type))
            category_id = cursor.lastrowid

        cursor.close()
        return category_id

    def insert_transactions(self, df: pd.DataFrame) -> dict:
        if self.connection is None:
            raise RuntimeError("Nao conectado ao banco de dados")

        cursor = self.connection.cursor()
        stats = {"inserted": 0, "failed": 0, "errors": []}

        insert_query = """
        INSERT INTO transactions (
            user_id, account_id, category_id, transaction_description,
            amount, transaction_date, transaction_type
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """

        try:
            self.connection.start_transaction()

            for idx, row in df.iterrows():
                try:
                    category_id = None
                    transaction_type = str(row["transaction_type"]).upper().strip()
                    if pd.notna(row["category"]) and row["category"] and transaction_type in {"EXPENSE", "INCOME"}:
                        category_id = self.get_or_insert_category(
                            row["category"],
                            int(row["user_id"]),
                            transaction_type,
                        )

                    values = (
                        int(row["user_id"]),
                        int(row["account_id"]),
                        category_id,
                        str(row["transaction_description"]),
                        float(row["amount"]),
                        row["transaction_date"],
                        str(row["transaction_type"]).upper(),
                    )
                    cursor.execute(insert_query, values)
                    stats["inserted"] += 1

                except (ValueError, TypeError, KeyError) as e:
                    stats["failed"] += 1
                    error_msg = f"Linha {idx + 2}: {str(e)}"
                    stats["errors"].append(error_msg)
                    print(f"⚠ {error_msg}")

            if stats["inserted"] > 0:
                self.connection.commit()
                print(f"✓ Commit realizado: {stats['inserted']} transacoes inseridas")
            else:
                self.connection.rollback()
                print("✗ Rollback: nenhuma transacao valida para inserir")

        except MysqlError as e:
            self.connection.rollback()
            raise RuntimeError(f"Erro durante insercao em BD: {e}") from e
        finally:
            cursor.close()

        return stats


def load_csv(input_path: Path) -> pd.DataFrame:
    df = pd.read_csv(input_path)

    normalized_columns = [col.strip().lower().replace(" ", "_") for col in df.columns]
    df.columns = normalized_columns

    column_map = {
        "date": "transaction_date",
        "transaction_date": "transaction_date",
        "transaction_description": "transaction_description",
        "category": "category",
        "amount": "amount",
        "type": "transaction_type",
        "transaction_type": "transaction_type",
    }

    df = df.rename(columns={col: column_map[col] for col in df.columns if col in column_map})

    required = {
        "category",
        "transaction_description",
        "amount",
        "transaction_date",
        "transaction_type",
    }
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Colunas ausentes no CSV: {sorted(missing)}")
    return df


def clean_and_validate(df: pd.DataFrame, user_id: int, account_id: int) -> pd.DataFrame:
    clean = df.copy()

    clean["transaction_date"] = pd.to_datetime(clean["transaction_date"], errors="coerce")
    clean = clean.dropna(subset=["transaction_date", "amount", "transaction_type"])

    clean["amount"] = pd.to_numeric(clean["amount"], errors="coerce")
    clean = clean.dropna(subset=["amount"])

    clean["category"] = clean["category"].astype(str).str.strip()
    clean["category"] = clean["category"].replace("", None)

    clean["transaction_type"] = clean["transaction_type"].str.upper().str.strip()
    clean = clean[clean["transaction_type"].isin(["INCOME", "EXPENSE"])]

    clean["user_id"] = user_id
    clean["account_id"] = account_id
    required_cols = [
        "user_id",
        "account_id",
        "category",
        "transaction_description",
        "amount",
        "transaction_date",
        "transaction_type",
    ]
    clean = clean[required_cols].reset_index(drop=True)

    return clean


def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    clean = df.copy()
    clean["abs_amount"] = clean["amount"].abs()
    clean["weekday"] = clean["transaction_date"].dt.day_name()
    clean["month"] = clean["transaction_date"].dt.to_period("M").astype(str)
    clean["is_expense"] = (clean["transaction_type"] == "EXPENSE").astype(int)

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


def parse_args() -> argparse.Namespace:
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    parser = argparse.ArgumentParser(description="ETL financeiro com BD e Gemini")
    parser.add_argument("--input", required=True, help="CSV de transacoes")
    parser.add_argument("--db-host", default=os.getenv("DB_HOST"), help="Host do banco")
    parser.add_argument("--db-user", default=os.getenv("DB_USER"), help="Usuario do banco")
    parser.add_argument("--db-password", default=os.getenv("DB_PASSWORD"), help="Senha do banco")
    parser.add_argument("--db-name", default=os.getenv("DB_NAME"), help="Nome do banco")
    parser.add_argument("--db-port", type=int, default=int(os.getenv("DB_PORT", "3306")), help="Porta do banco")  # [CORRIGIDO] estava faltando
    parser.add_argument(
        "--etl-user-email",
        default=os.getenv("ETL_USER_EMAIL"),
        help="Email do usuario ETL para resolucao de user_id e account_id",
    )
    parser.add_argument("--run-gemini", action="store_true", help="Aciona Gemini no final")
    parser.add_argument("--model", default=os.getenv("GEMINI_MODEL", "gemini-1.5-pro"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if not all([args.db_host, args.db_user, args.db_password, args.db_name]):
        raise ValueError(
            "Credenciais do banco obrigatorias: --db-host, --db-user, --db-password, --db-name"
        )

    
    if not args.etl_user_email:
        raise ValueError("Email do usuario ETL obrigatorio: --etl-user-email ou ETL_USER_EMAIL")

    db_config = DatabaseConfig(
        host=args.db_host,
        user=args.db_user,
        password=args.db_password,
        database=args.db_name,
        port=args.db_port,  # [CORRIGIDO] era args.db_port mas o argumento não existia no parser
    )

    config = EtlConfig(
        input_path=Path(args.input),
        run_gemini=args.run_gemini,
        gemini_model=args.model,
        etl_user_email=args.etl_user_email,  # [ALTERADO] substituiu user_id e account_id
        db_config=db_config,
    )

    if not config.input_path.exists():
        raise FileNotFoundError(f"Arquivo nao encontrado: {config.input_path}")

    print("\n=== INICIANDO ETL FINANCEIRO ===\n")

    print("1️⃣  Carregando CSV...")
    raw = load_csv(config.input_path)
    print(f"   → {len(raw)} linhas carregadas")

    print("2️⃣  Conectando ao banco de dados...")  # [ALTERADO] conexao antecipada para resolver email
    db_manager = DatabaseManager(db_config)
    try:
        db_manager.connect()

        print("3️⃣  Buscando usuario pelo email ETL...")  # [NOVO] etapa de resolucao do email
        user_id, account_id = db_manager.get_user_and_account_by_email(config.etl_user_email)
        print(f"   → user_id={user_id}, account_id={account_id}")

        print("4️⃣  Limpando e validando dados...")
        clean = clean_and_validate(raw, user_id, account_id)  # [ALTERADO] IDs vem do banco agora
        print(f"   → {len(clean)} linhas validas para insercao")

        if len(clean) == 0:
            raise ValueError("Nenhuma transacao valida apos limpeza")

        print("5️⃣  Inserindo transacoes no banco...")
        stats = db_manager.insert_transactions(clean)
        print(f"   → Inseridas: {stats['inserted']}")
        if stats["failed"] > 0:
            print(f"   → Falhadas: {stats['failed']}")
            for error in stats["errors"][:5]:
                print(f"      {error}")
            if len(stats["errors"]) > 5:
                print(f"      ... e {len(stats['errors']) - 5} erro(s) mais")

    finally:
        db_manager.disconnect()

    if config.run_gemini:
        print("6️⃣  Computando features para Gemini...")
        features = compute_features(clean)
        print(f"   → {len(features)} registros de features agregadas")

        print("7️⃣  Chamando Gemini API...")
        result_text = call_gemini(features, config.gemini_model)
        print("   → Regras Gemini geradas com sucesso")
        print(f"\n📋 Regras de Risco:\n{result_text}\n")
    else:
        print("6️⃣  (Gemini desativado - use --run-gemini para ativar)\n")

    print("=== ETL FINALIZADO COM SUCESSO ===\n")


if __name__ == "__main__":
    main()