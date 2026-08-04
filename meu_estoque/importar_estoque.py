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
    
    # Limpa a tabela antiga se existir e cria uma zerada
    cursor.execute('DROP TABLE IF EXISTS produtos')
    
    # ADICIONADO: Coluna 'categoria' recriada para evitar o erro no app.py
    cursor.execute('''
        CREATE TABLE produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            categoria TEXT,
            quantidade INTEGER NOT NULL,
            preco REAL NOT NULL,
            estoque_minimo INTEGER
        )
    ''')
    
    total_adicionado = 0
    
    for aba in abas:
        print(f"Importando aba: {aba}...")
        df = pd.read_excel('ESTOQUE.xlsx', sheet_name=aba, header=1)
        
        # Ignora linhas totalmente vazias onde não há nome de produto
        df = df.dropna(subset=['Produto (A-Z)'])
        
        for index, linha in df.iterrows():
            categoria = aba.split(' - ')[-1]
            nome_produto = str(linha['Produto (A-Z)']).strip()
            # Mantendo o formato de nome que você usava
            nome = f"[{categoria}] {nome_produto}"
            
            try:
                quantidade = int(linha['Estoque Atual'])
            except:
                quantidade = 0
                
            preco = 0.0
            
            try:
                estoque_min_planilha = linha['Estoque Mínimo']
                if pd.isna(estoque_min_planilha):
                    estoque_minimo = None
                else:
                    estoque_minimo = int(estoque_min_planilha)
            except KeyError:
                estoque_minimo = None
            except ValueError:
                estoque_minimo = None
            
            # ADICIONADO: Inserindo a 'categoria' junto com os outros dados
            cursor.execute('''
                INSERT INTO produtos (nome, categoria, quantidade, preco, estoque_minimo) 
                VALUES (?, ?, ?, ?, ?)
            ''', (nome, categoria, quantidade, preco, estoque_minimo))
            
            total_adicionado += 1

    conn.commit()
    conn.close()
    print(f"\n✅ Sucesso total! {total_adicionado} produtos importados direto para o estoque.db, com o estoque mínimo configurado!")

if __name__ == '__main__':
    criar_banco_da_planilha()