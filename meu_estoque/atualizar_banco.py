import sqlite3

def atualizar():
    conn = sqlite3.connect('estoque.db')
    cursor = conn.cursor()
    
    try:
        # Tenta adicionar a coluna 'categoria' na tabela 'produtos'
        cursor.execute("ALTER TABLE produtos ADD COLUMN categoria TEXT DEFAULT 'Alimentos'")
        print("[SUCESSO] Coluna 'categoria' adicionada com sucesso à tabela produtos!")
    except sqlite3.OperationalError as e:
        print(f"[AVISO] Não foi possível adicionar: {e} (A coluna provavelmente já existe).")
        
    conn.commit()
    conn.close()

if __name__ == '__main__':
    atualizar()