import sqlite3
import pandas as pd

def criar_banco_da_planilha():
    abas = [
        'CONTROLE - ALIMENTOS', 
        'CONTROLE - UTENSÍLIOS', 
        'CONTROLE - PAPELARIA', 
        'CONTROLE - EVENTOS', 
        'CONTROLE - TECIDOS', 
        'CONTROLE - MOBILIÁRIOS'
    ]
    
    print("Lendo sua planilha ESTOQUE.xlsx... Aguarde, pvt!")
    
    conn = sqlite3.connect('estoque.db')
    cursor = conn.cursor()
    
    # Criando a tabela com a nova coluna "categoria"
    cursor.execute('DROP TABLE IF EXISTS produtos')
    cursor.execute('''
        CREATE TABLE produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            categoria TEXT NOT NULL,
            quantidade INTEGER NOT NULL
        )
    ''')
    
    total_adicionado = 0
    
    for aba in abas:
        print(f"Importando aba: {aba}...")
        df = pd.read_excel('ESTOQUE.xlsx', sheet_name=aba, header=1)
        df = df.dropna(subset=['Produto (A-Z)'])
        
        for index, linha in df.iterrows():
            categoria = aba.split(' - ')[-1].strip()
            nome = str(linha['Produto (A-Z)']).strip()
            
            try:
                quantidade = int(linha['Estoque Atual'])
            except:
                quantidade = 0
                
            # Insere no banco com a categoria separada do nome
            cursor.execute('''
                INSERT INTO produtos (nome, categoria, quantidade) 
                VALUES (?, ?, ?)
            ''', (nome, categoria, quantidade))
            
            total_adicionado += 1

    conn.commit()
    conn.close()
    print(f"\n✅ Sucesso total! {total_adicionado} produtos importados direto para o estoque.db!")

if __name__ == '__main__':
    criar_banco_da_planilha()