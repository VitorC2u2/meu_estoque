import sqlite3

def corrigir():
    conn = sqlite3.connect('estoque.db')
    cursor = conn.cursor()
    
    try:
        cursor.execute("ALTER TABLE produtos ADD COLUMN categoria TEXT DEFAULT 'Geral'")
        print("Coluna 'categoria' adicionada com sucesso!")
    except Exception as e:
        print(f"Aviso: {e} (provavelmente a coluna já existe).")
        
    try:
        cursor.execute("ALTER TABLE produtos ADD COLUMN estoque_minimo INTEGER DEFAULT 5")
        print("Coluna 'estoque_minimo' adicionada com sucesso!")
    except Exception as e:
        print(f"Aviso: {e} (provavelmente a coluna já existe).")
        
    conn.commit()
    conn.close()
    print("Banco de dados corrigido e atualizado!")

if __name__ == '__main__':
    corrigir()