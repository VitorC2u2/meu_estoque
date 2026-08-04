import sqlite3

def criar_tabela():
    conn = sqlite3.connect('estoque.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS movimentacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id INTEGER,
            nome_produto TEXT,
            tipo TEXT,
            quantidade INTEGER,
            responsavel TEXT,
            data_hora TIMESTAMP DEFAULT (datetime('now', 'localtime'))
        )
    ''')
    
    conn.commit()
    conn.close()
    print("Tabela de movimentações criada com sucesso!")

if __name__ == '__main__':
    criar_tabela()