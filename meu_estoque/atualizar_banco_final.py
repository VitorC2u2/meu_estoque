import sqlite3

def atualizar_banco():
    conn = sqlite3.connect('estoque.db')
    cursor = conn.cursor()
    
    # Adiciona a coluna categoria se não existir
    try:
        cursor.execute("ALTER TABLE produtos ADD COLUMN categoria TEXT DEFAULT 'Geral';")
        print("[+] Coluna 'categoria' adicionada com sucesso!")
    except sqlite3.OperationalError:
        print("[!] A coluna 'categoria' já existe.")
        
    # Adiciona a coluna estoque_minimo se não existir
    try:
        cursor.execute("ALTER TABLE produtos ADD COLUMN estoque_minimo INTEGER DEFAULT 5;")
        print("[+] Coluna 'estoque_minimo' adicionada com sucesso!")
    except sqlite3.OperationalError:
        print("[!] A coluna 'estoque_minimo' já existe.")
        
    conn.commit()
    conn.close()
    print("\nBanco de dados atualizado com sucesso!")

if __name__ == '__main__':
    atualizar_banco()