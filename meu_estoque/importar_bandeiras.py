import os
import sqlite3
import pandas as pd
from openpyxl import load_workbook
import io

DB_PATH = 'estoque.db'
EXCEL_PATH = 'BANDEIRAS.xlsx'
IMG_DIR = 'static/img/bandeiras'

# 1. Cria a pasta de imagens se não existir
os.makedirs(IMG_DIR, exist_ok=True)

# 2. Conecta ao banco e limpa a tabela para evitar duplicações
conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()
cursor.execute('DELETE FROM bandeiras')

print("Lendo a planilha...")
xls = pd.ExcelFile(EXCEL_PATH)
wb = load_workbook(EXCEL_PATH, data_only=True)

def processar_aba(nome_aba, tipo_bandeira, coluna_nome, coluna_estoque):
    print(f"\nProcessando: {nome_aba}")
    df = pd.read_excel(xls, sheet_name=nome_aba)
    ws = wb[nome_aba]
    
    # Dicionário para guardar as imagens encontradas (Linha -> Imagem)
    imagens_por_linha = {}
    for image in ws._images:
        try:
            # Pega a linha onde a imagem está "ancorada" (0-indexado para 1-indexado)
            linha_excel = image.anchor._from.row + 1
            imagens_por_linha[linha_excel] = image
        except AttributeError:
            continue

    # Percorrer as linhas do Pandas
    for index, row in df.iterrows():
        nome = str(row[coluna_nome]).strip()
        if pd.isna(nome) or nome == 'nan':
            continue
            
        tem_estoque = str(row[coluna_estoque]).strip()
        qtd_mastro = int(row['Qtd. Mastro']) if pd.notna(row['Qtd. Mastro']) else 0
        qtd_mesa = int(row['Qtd. Mesa']) if pd.notna(row['Qtd. Mesa']) else 0
        
        # O Pandas é 0-indexado, e o cabeçalho do Excel é a linha 1.
        # Portanto, o index 0 do Pandas é a linha 2 no Excel.
        linha_atual_excel = index + 2 
        
        nome_arquivo_img = f"{nome.replace(' ', '_').lower()}.png"
        imagem_salva = None
        
        # Verifica se achou uma imagem flutuando na mesma linha dessa bandeira
        if linha_atual_excel in imagens_por_linha:
            img = imagens_por_linha[linha_atual_excel]
            caminho_img = os.path.join(IMG_DIR, nome_arquivo_img)
            try:
                # Salva a imagem na pasta static/img/bandeiras
                with open(caminho_img, 'wb') as f:
                    f.write(img._data())
                imagem_salva = nome_arquivo_img
                print(f"  [+] Imagem extraída: {nome}")
            except Exception as e:
                print(f"  [-] Erro ao salvar imagem de {nome}: {e}")
        else:
            print(f"  [!] Nenhuma imagem encontrada para: {nome}")

        # Inserir no banco de dados
        cursor.execute('''
            INSERT INTO bandeiras (nome, tipo, tem_estoque, qtd_mastro, qtd_mesa, imagem)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (nome, tipo_bandeira, tem_estoque, qtd_mastro, qtd_mesa, imagem_salva))

# Processar as duas abas
processar_aba('Controle de Bandeiras Países', 'País', 'País', 'Tem no estoque?')
processar_aba('Controle de Bandeira Interno', 'Interno', 'Interno', 'Tem em estoque?')

conn.commit()
conn.close()

print("\nImportação concluída com sucesso!")
print(f"As imagens extraídas foram salvas em: {IMG_DIR}")