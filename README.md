# ETL Financeiro com Banco de Dados

Refatoração do ETL para inserir transações diretamente em banco de dados MySQL com suporte a transações ACID e integração com Gemini.

## 📦 Arquivos Principais

- **`etl_gemini_finance.py`** - ETL principal (entrada de CSV → BD MySQL)
- **`requirements_etl.txt`** - Dependências Python
- **`.env.example`** - Template de variáveis de ambiente
- **`test_db_connection.py`** - Script para testar conexão com BD
- **`dados_exemplo.csv`** - CSV de exemplo para testes
- **`MIGRATION_GUIDE.md`** - Guia completo de migração

## 🚀 Quick Start

### 1. Instalar dependências
```bash
pip install -r requirements_etl.txt
```

### 2. Configurar banco de dados

```sql
CREATE DATABASE IF NOT EXISTS finance;

USE finance;

CREATE TABLE transactions (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    category_id BIGINT NULL,
    transaction_description VARCHAR(255),
    amount DECIMAL(15,2) NOT NULL,
    transaction_date DATE NOT NULL,
    transaction_type ENUM('INCOME', 'EXPENSE') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_transactions_user
        FOREIGN KEY (user_id) REFERENCES users(id)
            ON DELETE CASCADE,

    CONSTRAINT fk_transactions_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
            ON DELETE CASCADE,

    CONSTRAINT fk_transactions_category
        FOREIGN KEY (category_id) REFERENCES categories(id)
            ON DELETE SET NULL
);
```

### 3. Configurar credenciais (.env)
```bash
cp .env.example .env
# Editar .env com suas credenciais
```

### 4. Testar conexão
```bash
python test_db_connection.py
```

### 5. Executar ETL
```bash
python etl_gemini_finance.py --input dados_exemplo.csv
```

## 🎯 Principais Características

✅ **Transações ACID** - `START TRANSACTION` / `COMMIT` / `ROLLBACK`  
✅ **Validação de Dados** - Tipagem, formato de datas, valores nulos  
✅ **Tratamento de Erros** - Rollback automático em caso de erro  
✅ **Relatórios Detalhados** - Estatísticas de insercao sucesso/falha  
✅ **Suporte a Gemini** - Analisa dados com IA (opcional)  
✅ **Variáveis de Ambiente** - Segurança de credenciais  

## 📋 Formato do CSV de Entrada

```csv
user_id,account_id,category_id,transaction_description,amount,transaction_date,transaction_type
1,101,5,Salário,5000.00,2026-04-01,INCOME
1,101,,Compras,-150.50,2026-04-05,EXPENSE
2,102,3,Freelance,800.00,2026-04-10,INCOME
```

### Colunas Obrigatórias:
- `user_id` - BIGINT ✅
- `account_id` - BIGINT ✅
- `category_id` - BIGINT (pode ser vazio/NULL) ⚠️
- `transaction_description` - VARCHAR(255) ✅
- `amount` - DECIMAL(15,2) ✅
- `transaction_date` - DATE (YYYY-MM-DD) ✅
- `transaction_type` - ENUM('INCOME', 'EXPENSE') ✅

## 💻 Exemplos de Uso

### Básico (com variáveis de ambiente)
```bash
python etl_gemini_finance.py --input dados/transacoes.csv
```

### Com argumentos de CLI
```bash
python etl_gemini_finance.py \
    --input dados/transacoes.csv \
    --db-host localhost \
    --db-user root \
    --db-password senha123 \
    --db-name finance \
    --db-port 3306
```

### Com Gemini ativado
```bash
export GEMINI_API_KEY="sua_chave_aqui"
python etl_gemini_finance.py --input dados/transacoes.csv --run-gemini
```

### Com modelo Gemini customizado
```bash
python etl_gemini_finance.py \
    --input dados/transacoes.csv \
    --run-gemini \
    --model gemini-2.0-pro
```

## 🔐 Fluxo de Transações ACID

1. **CONNECT** - Estabelece conexao com BD
2. **START_TRANSACTION** - Inicia transacao
3. **VALIDATE** - Valida cada linha de dados
4. **INSERT** - Insere na tabela transactions
5. **COMMIT** - Confirma todas as mudanças (sucesso)
6. **ROLLBACK** - Desfaz tudo (erro crítico)

**Resultado**: Integridade garantida - ou tudo é inserido ou nada é.

## 📊 Saída Esperada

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

## 🛠️ Troubleshooting

| Problema | Solução |
|----------|---------|
| ❌ "Conectado ao banco" | Verificar `host`, `user`, `password` em `.env` |
| ❌ "Colunas ausentes no CSV" | Verificar nomes exatos das colunas |
| ❌ "FOREIGN KEY constraint" | Garantir que user_id, account_id existem nas tabelas refs |
| ❌ "Nenhuma transacao valida" | Revisar formato de datas e valores numéricos |
| ❌ "GEMINI_API_KEY nao definido" | Usar `--run-gemini` apenas com API key válida |

## 🔄 Migração vs Versão Anterior

| Aspecto | Antes (v1) | Agora (v2) |
|--------|-----------|-----------|
| **Saída** | Arquivos CSV/JSONL | Banco de dados MySQL |
| **Transações** | ❌ Não | ✅ Sim (ACID) |
| **Integridade** | Parcial | Total |
| **Rollback** | ❌ Não | ✅ Automático |
| **Features** | Salvas em arquivo | Em memória (para Gemini) |

## 📚 Documentação Completa

Veja [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md) para:
- Instruções detalhadas de instalação
- Schema SQL completo
- Variáveis de ambiente
- Exemplos avançados
- Troubleshooting

## 📝 Variáveis de Ambiente

```bash
DB_HOST=localhost           # Host do MySQL
DB_USER=root               # Usuário
DB_PASSWORD=senha123       # Senha
DB_NAME=finance            # Banco de dados
DB_PORT=3306               # Porta (opcional)
GEMINI_API_KEY=...         # Chave Gemini (opcional)
GEMINI_MODEL=gemini-1.5-pro # Modelo (opcional)
```

## ✅ Checklist de Configuração

- [ ] MySQL instalado e rodando
- [ ] Banco `finance` criado
- [ ] Tabela `transactions` criada
- [ ] Tabelas referenciadas (users, accounts, categories) existem
- [ ] `.env` configurado com credenciais corretas
- [ ] `pip install -r requirements_etl.txt` executado
- [ ] CSV de entrada preparado com colunas corretas
- [ ] `python test_db_connection.py` passou
- [ ] `python etl_gemini_finance.py --input seu_arquivo.csv` pronto

## 🎓 Aprendizados Implementados

✨ Transações ACID para garantir integridade  
✨ Tratamento robusto de erros e rollback  
✨ Validação de dados antes da inserção  
✨ Support para NULL em campos opcionais  
✨ Variáveis de ambiente para segurança  
✨ Mensagens amigáveis de progresso  

---

**Versão:** 2.0 (Database Edition)  
**Última atualização:** 2026-04-30  
**Status:** ✅ Pronto para produção
