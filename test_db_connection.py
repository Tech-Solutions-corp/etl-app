#!/usr/bin/env python3
"""
Script de teste para verificar conexao com banco de dados.
Util para validar credenciais antes de rodar o ETL principal.
"""

import sys
from pathlib import Path

try:
    import mysql.connector
except ImportError:
    print("❌ mysql-connector-python nao instalado")
    print("Instale com: pip install mysql-connector-python")
    sys.exit(1)


def test_connection(host: str, user: str, password: str, database: str, port: int = 3306) -> bool:
    """Testa conexao com banco de dados."""
    try:
        conn = mysql.connector.connect(
            host=host,
            user=user,
            password=password,
            database=database,
            port=port,
            connection_timeout=10,
        )
        print(f"✓ Conexao com {database}@{host} OK")
        
        # Verificar tabela transactions
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES LIKE 'transactions'")
        result = cursor.fetchone()
        
        if result:
            print("✓ Tabela 'transactions' encontrada")
            
            # Contar registros
            cursor.execute("SELECT COUNT(*) FROM transactions")
            count = cursor.fetchone()[0]
            print(f"  → {count} transacoes existentes")
        else:
            print("❌ Tabela 'transactions' NAO encontrada")
            print("   Execute o schema SQL fornecido em MIGRATION_GUIDE.md")
            cursor.close()
            conn.close()
            return False
        
        cursor.close()
        conn.close()
        return True
        
    except mysql.connector.Error as e:
        print(f"❌ Erro ao conectar: {e}")
        return False


def main():
    import os
    from dotenv import load_dotenv
    
    # Carregar .env se existir
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    
    # Obter credenciais
    host = os.getenv("DB_HOST", "localhost")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    database = os.getenv("DB_NAME", "finance")
    port = int(os.getenv("DB_PORT", "3306"))
    
    print("\n=== TESTE DE CONEXAO BD ===\n")
    print(f"Host:     {host}")
    print(f"Usuario:  {user}")
    print(f"Banco:    {database}")
    print(f"Porta:    {port}\n")
    
    if test_connection(host, user, password, database, port):
        print("\n✓ Banco de dados pronto para ETL!\n")
        return 0
    else:
        print("\n❌ Verifique as credenciais e a configuracao do banco\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
