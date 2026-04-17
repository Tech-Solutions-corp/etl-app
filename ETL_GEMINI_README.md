# ETL Gemini Finance

Script: etl_gemini_finance.py

## Objetivo
Gerar dataset de treino para IA a partir de transacoes financeiras e, opcionalmente, solicitar ao Gemini um modelo textual de risco com regras e recomendacoes.

## Dependencias
Instale com:

```bash
pip install -r requirements_etl.txt
```

## Formato minimo do CSV de entrada
Colunas obrigatorias:
- user_id
- account_id
- category_id
- transaction_description
- amount
- transaction_date (YYYY-MM-DD)
- transaction_type (INCOME ou EXPENSE)

## Execucao
Somente ETL:

```bash
python etl_gemini_finance.py --input dados/transacoes.csv --output artifacts
```

ETL + Gemini:

```bash
set GEMINI_API_KEY=sua_chave
python etl_gemini_finance.py --input dados/transacoes.csv --output artifacts --run-gemini
```

## Saidas
- features_YYYYMMDD_HHMMSS.csv
- training_YYYYMMDD_HHMMSS.jsonl
- gemini_rules_YYYYMMDD_HHMMSS.json (quando --run-gemini)

## Seguranca
- Nao versionar API keys em codigo.
- Use variaveis de ambiente para credenciais.
- Remova PII sensivel do CSV antes de enviar para qualquer modelo externo.
