# Guia de Migração: ETL de Arquivos para Banco de Dados

## 🔧 Pré-requisitos

### 1. Criar ambiente virtual (venv)
```bash
# Criar virtual environment
python -m venv venv

# Ativar (Windows PowerShell)
.\venv\Scripts\Activate.ps1

# Ativar (Windows CMD)
venv\Scripts\activate.bat

# Ativar (macOS/Linux)
source venv/bin/activate
```

### 2. Instalar dependências
```bash
pip install -r requirements_etl.txt
```

### 3. Configurar credenciais do banco

Opção A: Copiar `.env.example` para `.env` e preencher:
```bash
cp .env.example .env
```

Opção B: Usar argumentos de linha de comando (override das variáveis de ambiente)

## 🚀 Como Usar

### Uso básico (com variáveis de ambiente)
```bash
python etl_gemini_finance.py --input dados/transacoes.csv
```

### Uso com argumentos de CLI
```bash
python etl_gemini_finance.py \
    --input dados/transacoes.csv \
    --db-host localhost \
    --db-user root \
    --db-password sua_senha \
    --db-name finance
```

### Com Gemini ativado
```bash
python etl_gemini_finance.py \
    --input dados/transacoes.csv \
    --run-gemini
```

### Com Gemini e modelo customizado
```bash
python etl_gemini_finance.py \
    --input dados/transacoes.csv \
    --run-gemini \
    --model gemini-2.0-pro
```

## 📊 CSV de Entrada

O arquivo CSV deve conter as seguintes colunas (obrigatórias):
- `user_id` - BIGINT, obrigatório
- `account_id` - BIGINT, obrigatório
- `category_id` - BIGINT, pode ser NULL/vazio
- `transaction_description` - VARCHAR(255)
- `amount` - DECIMAL(15,2)
- `transaction_date` - DATE (formatos: YYYY-MM-DD, DD/MM/YYYY, etc)
- `transaction_type` - ENUM: 'INCOME' ou 'EXPENSE'

### Exemplo de CSV:
```csv
user_id,account_id,category_id,transaction_description,amount,transaction_date,transaction_type
1,101,5,Salário mensal,5000.00,2026-04-01,INCOME
1,101,,Compras supermercado,-150.50,2026-04-05,EXPENSE
2,102,3,Freelance design,800.00,2026-04-10,INCOME
```

## 🔐 Fluxo com Transações ACID

1. **START TRANSACTION** - Inicia transação
2. **INSERT** - Insere cada linha com validação
3. **COMMIT** - Confirma todas as mudanças (se tudo OK)
4. **ROLLBACK** - Desfaz tudo em caso de erro crítico

Características de segurança:
- ✅ `category_id` permite NULL (conforme schema)
- ✅ Validação de tipos (user_id, account_id devem ser números)
- ✅ Validação de `transaction_type` (apenas INCOME/EXPENSE)
- ✅ Rollback automático em erro
- ✅ Relatório de insercões sucesso/falha

## 📈 Saída

A execução mostra:
```
=== INICIANDO ETL FINANCEIRO ===

1️⃣  Carregando CSV...
   → 150 linhas carregadas
2️⃣  Limpando e validando dados...
   → 148 linhas validas para insercao
3️⃣  Conectando ao banco de dados...
✓ Conectado ao banco: finance@localhost
4️⃣  Inserindo transacoes no banco...
✓ Commit realizado: 148 transacoes inseridas
5️⃣  (Gemini desativado - use --run-gemini para ativar)

=== ETL FINALIZADO COM SUCESSO ===
```

## 🐛 Troubleshooting

### Erro: "Conectado ao banco: database@host"
Verificar credenciais em `.env` ou argumentos CLI

### Erro: "Colunas ausentes no CSV"
Verificar se o CSV tem todas as colunas obrigatórias

### Erro: "Nenhuma transacao valida apos limpeza"
Os dados do CSV têm valores inválidos. Revisar formatos de:
- Datas (YYYY-MM-DD)
- Valores numéricos (user_id, account_id, amount)
- Tipos de transação (INCOME/EXPENSE)

### Erro: "FOREIGN KEY constraint failed"
Os IDs (user_id, account_id, category_id) devem existir nas tabelas referenciadas

##  Variáveis de Ambiente

```
DB_HOST          → Host do servidor MySQL (default: None)
DB_USER          → Usuário do MySQL (default: None)
DB_PASSWORD      → Senha do MySQL (default: None)
DB_NAME          → Nome do banco (default: None)
DB_PORT          → Porta (default: 3306)
GEMINI_API_KEY   → Chave da API Gemini (opcional)
GEMINI_MODEL     → Modelo Gemini (default: gemini-1.5-pro)
```

CLI override (prioridade maior):
```bash
--db-host, --db-user, --db-password, --db-name, --db-port
--model (para GEMINI_MODEL)
```
