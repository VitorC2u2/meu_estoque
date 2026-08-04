from flask import Flask, render_template, request, redirect, flash, session, url_for
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from zeroconf import ServiceInfo, Zeroconf
import socket
import re

import zeroconf

app = Flask(__name__)
app.secret_key = 'chave_secreta_super_segura_para_empresa'

def get_db_connection():
    conn = sqlite3.connect('estoque.db')
    conn.row_factory = sqlite3.Row 
    return conn

def init_db():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS produtos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            categoria TEXT NOT NULL,
            quantidade INTEGER NOT NULL,
            estoque_minimo INTEGER DEFAULT 5
        )
    ''')
    
    conn.execute('''
        CREATE TABLE IF NOT EXISTS movimentacoes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            produto_id INTEGER,
            nome_produto TEXT,
            tipo TEXT,
            quantidade INTEGER,
            responsavel TEXT,
            valor_antigo TEXT,
            valor_novo TEXT,
            data_hora DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Adiciona colunas caso a tabela já exista sem elas (migração automática)
    try:
        conn.execute("ALTER TABLE movimentacoes ADD COLUMN valor_antigo TEXT")
    except sqlite3.OperationalError:
        pass
        
    try:
        conn.execute("ALTER TABLE movimentacoes ADD COLUMN valor_novo TEXT")
    except sqlite3.OperationalError:
        pass

    conn.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'
        )
    ''')

    conn.execute('''
        CREATE TABLE IF NOT EXISTS bandeiras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            tipo TEXT NOT NULL,
            tem_estoque TEXT,
            qtd_mastro INTEGER DEFAULT 0,
            qtd_mesa INTEGER DEFAULT 0,
            imagem TEXT
        )
    ''')
    
    user = conn.execute('SELECT * FROM usuarios WHERE username = "admin"').fetchone()
    if not user:
        senha_hash = generate_password_hash('123456')
        conn.execute('INSERT INTO usuarios (username, password, role) VALUES (?, ?, ?)', ('admin', senha_hash, 'admin'))
    else:
        conn.execute('UPDATE usuarios SET role = "admin" WHERE username = "admin"')
        
    conn.commit()
    conn.close()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Por favor, faça login para acessar o sistema.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get('role') != 'admin':
            flash('Acesso negado! Apenas administradores podem gerenciar usuários.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM usuarios WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            return redirect(url_for('index'))
        else:
            flash('Usuário ou senha incorretos.', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    busca = request.args.get('busca', '')
    categoria_filtro = request.args.get('categoria', '')
    
    conn = get_db_connection()
    
    # Garante que os itens de Utensílios, Tecidos e Mobiliários tenham o mínimo igual à quantidade caso esteja nulo
    conn.execute('''
        UPDATE produtos 
        SET estoque_minimo = quantidade 
        WHERE UPPER(TRIM(categoria)) IN ('UTENSÍLIOS', 'TECIDOS', 'MOBILIÁRIOS', 'DESCARTÁVEIS', 'DESCARTAVEIS') 
        AND (estoque_minimo IS NULL OR estoque_minimo = 0)
    ''')
    conn.commit()

    categorias_fixas = ['ALIMENTOS', 'DESCARTÁVEIS', 'EVENTOS', 'MOBILIÁRIOS', 'PAPELARIA', 'TECIDOS', 'UTENSÍLIOS']
    categorias_db = conn.execute('SELECT DISTINCT categoria FROM produtos ORDER BY categoria').fetchall()
    categorias_banco = [cat['categoria'] for cat in categorias_db]
    categorias = sorted(list(set(categorias_fixas + categorias_banco)))
    
    query = 'SELECT * FROM produtos WHERE 1=1'
    params = []
    
    if busca:
        query += ' AND nome LIKE ?'
        params.append('%' + busca + '%')
    if categoria_filtro:
        query += ' AND categoria = ?'
        params.append(categoria_filtro)
        
    query += ' ORDER BY categoria, nome'
    
    produtos = conn.execute(query, params).fetchall()
    total_produtos = len(produtos)
    conn.close()
    
    return render_template('index.html', produtos=produtos, total_produtos=total_produtos, busca=busca, categoria_filtro=categoria_filtro, categorias=categorias)

@app.route('/novo')
@login_required
def novo_produto():
    conn = get_db_connection()
    categorias_db = conn.execute('SELECT DISTINCT categoria FROM produtos ORDER BY categoria').fetchall()
    categorias = [cat['categoria'] for cat in categorias_db]
    conn.close()
    return render_template('novo.html', categorias=categorias)

@app.route('/adicionar', methods=['POST'])
@login_required
def adicionar():
    nome_cru = request.form['nome']
    categoria = request.form['categoria']
    quantidade = int(request.form['quantidade'])
    
    nome = re.sub(r'^\[.*?\]\s*', '', nome_cru).strip()
    cat_upper = categoria.strip().upper()
    
    if cat_upper in ('UTENSÍLIOS', 'TECIDOS', 'MOBILIÁRIOS', 'DESCARTÁVEIS', 'DESCARTAVEIS'):
        estoque_minimo = quantidade
    else:
        estoque_minimo_form = request.form.get('estoque_minimo')
        estoque_minimo = int(estoque_minimo_form) if estoque_minimo_form else 5
        
    preco = 0.0 
    
    try:
        conn = get_db_connection()
        conn.execute('''
            INSERT INTO produtos (nome, categoria, quantidade, preco, estoque_minimo) 
            VALUES (?, ?, ?, ?, ?)
        ''', (nome, categoria, quantidade, preco, estoque_minimo))
        conn.commit()
        conn.close()
        flash('Produto adicionado com sucesso!', 'success')
    except Exception as e:
        flash(f'Erro ao adicionar produto: {e}', 'danger')
        
    return redirect(url_for('index'))

@app.route('/deletar/<int:id>')
@login_required
def deletar(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM produtos WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash('Produto excluído com sucesso!', 'warning')
    return redirect(url_for('index'))

@app.route('/editar/<int:id>', methods=['GET', 'POST'])
@login_required
def editar(id):
    conn = get_db_connection()
    if request.method == 'POST':
        nome = request.form['nome']
        categoria = request.form['categoria']
        quantidade = request.form['quantidade']
        conn.execute('UPDATE produtos SET nome = ?, categoria = ?, quantidade = ? WHERE id = ?', (nome, categoria, quantidade, id))
        conn.commit()
        conn.close()
        flash('Produto atualizado com sucesso!', 'success')
        return redirect(url_for('index'))
    else:
        produto = conn.execute('SELECT * FROM produtos WHERE id = ?', (id,)).fetchone()
        categorias_db = conn.execute('SELECT DISTINCT categoria FROM produtos ORDER BY categoria').fetchall()
        categorias = [cat['categoria'] for cat in categorias_db]
        conn.close()
        return render_template('editar.html', produto=produto, categorias=categorias)

# ROTA DE EDIÇÃO VIA MODAL COM AUDITORIA DETALHADA "DE PARA"
@app.route('/editar_produto/<int:id>', methods=['POST'])
@login_required
def editar_produto(id):
    nome_cru = request.form['nome']
    categoria_nova = request.form['categoria']
    quantidade_nova = int(request.form['quantidade'])
    
    nome_novo = re.sub(r'^\[.*?\]\s*', '', nome_cru).strip()
    nome_editor = session.get('username', 'Usuário do Sistema')
    cat_upper = categoria_nova.strip().upper()
    
    if cat_upper in ('UTENSÍLIOS', 'TECIDOS', 'MOBILIÁRIOS', 'DESCARTÁVEIS', 'DESCARTAVEIS'):
        estoque_minimo_novo = quantidade_nova
    else:
        estoque_minimo_form = request.form.get('estoque_minimo')
        estoque_minimo_novo = int(estoque_minimo_form) if estoque_minimo_form else 5

    conn = get_db_connection() 
    
    # Busca os dados antigos para montar o comparativo exato
    produto_antigo = conn.execute('SELECT * FROM produtos WHERE id = ?', (id,)).fetchone()
    
    mudancas = []
    if produto_antigo['nome'] != nome_novo:
        mudancas.append(f"• Nome: de '{produto_antigo['nome']}' para '{nome_novo}'")
    if produto_antigo['categoria'] != categoria_nova:
        mudancas.append(f"• Categoria: de '{produto_antigo['categoria']}' para '{categoria_nova}'")
    if produto_antigo['quantidade'] != quantidade_nova:
        mudancas.append(f"• Quantidade: de '{produto_antigo['quantidade']}' para '{quantidade_nova}'")
    if produto_antigo['estoque_minimo'] != estoque_minimo_novo:
        mudancas.append(f"• Estoque Mínimo: de '{produto_antigo['estoque_minimo']}' para '{estoque_minimo_novo}'")
    
    descricao_mudanca = "\n".join(mudancas) if mudancas else "Nenhuma alteração detalhada registrada."

    # Atualiza o produto
    conn.execute('''
        UPDATE produtos 
        SET nome = ?, categoria = ?, quantidade = ?, estoque_minimo = ?
        WHERE id = ?
    ''', (nome_novo, categoria_nova, quantidade_nova, estoque_minimo_novo, id))
    
    # Registra na tabela de movimentações com os detalhes da modificação
    conn.execute('''
        INSERT INTO movimentacoes (produto_id, nome_produto, tipo, quantidade, responsavel, valor_antigo, valor_novo)
        VALUES (?, ?, 'Edição', ?, ?, ?, ?)
    ''', (id, nome_novo, quantidade_nova, nome_editor, "Alteração de Cadastro", descricao_mudanca))
    
    conn.commit()
    conn.close()
    
    flash('Produto atualizado com sucesso!', 'success')
    return redirect(url_for('index'))

@app.route('/usuarios')
@login_required
@admin_required
def usuarios():
    conn = get_db_connection()
    lista_usuarios = conn.execute('SELECT id, username, role FROM usuarios').fetchall()
    conn.close()
    return render_template('usuarios.html', usuarios=lista_usuarios)

@app.route('/usuarios/adicionar', methods=['POST'])
@login_required
@admin_required
def adicionar_usuario():
    username = request.form['username']
    password = request.form['password']
    role = request.form['role']
    senha_hash = generate_password_hash(password)
    
    try:
        conn = get_db_connection()
        conn.execute('INSERT INTO usuarios (username, password, role) VALUES (?, ?, ?)', (username, senha_hash, role))
        conn.commit()
        flash('Usuário criado com sucesso!', 'success')
    except sqlite3.IntegrityError:
        flash('Erro: Nome de usuário já existe no sistema.', 'danger')
    finally:
        conn.close()
        
    return redirect('/usuarios')

@app.route('/usuarios/deletar/<int:id>')
@login_required
@admin_required
def deletar_usuario(id):
    if session['user_id'] == id:
        flash('Você não pode deletar sua própria conta!', 'danger')
        return redirect('/usuarios')
        
    conn = get_db_connection()
    conn.execute('DELETE FROM usuarios WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash('Usuário deletado com sucesso!', 'warning')
    return redirect('/usuarios')

@app.route('/usuarios/editar/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def editar_usuario(id):
    conn = get_db_connection()
    if request.method == 'POST':
        username = request.form['username']
        role = request.form['role']
        nova_senha = request.form['password']
        
        if nova_senha:
            senha_hash = generate_password_hash(nova_senha)
            conn.execute('UPDATE usuarios SET username = ?, role = ?, password = ? WHERE id = ?', (username, role, senha_hash, id))
        else:
            conn.execute('UPDATE usuarios SET username = ?, role = ? WHERE id = ?', (username, role, id))
            
        conn.commit()
        conn.close()
        flash('Usuário atualizado com sucesso!', 'success')
        return redirect('/usuarios')
    else:
        usuario = conn.execute('SELECT id, username, role FROM usuarios WHERE id = ?', (id,)).fetchone()
        conn.close()
        return render_template('editar_usuario.html', usuario=usuario)

@app.route('/baixo_estoque')
def baixo_estoque():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    produtos = conn.execute('''
        SELECT * FROM produtos 
        WHERE UPPER(TRIM(categoria)) NOT IN ('UTENSÍLIOS', 'TECIDOS', 'MOBILIÁRIOS', 'DESCARTÁVEIS', 'DESCARTAVEIS')
        AND quantidade <= COALESCE(estoque_minimo, 5)
        ORDER BY categoria, nome
    ''').fetchall()
    
    conn.close()
    return render_template('baixo_estoque.html', produtos=produtos)

@app.route('/bandeiras')
@login_required
def bandeiras():
    conn = get_db_connection()
    bandeiras = conn.execute('SELECT * FROM bandeiras ORDER BY tipo, nome').fetchall()
    conn.close()
    return render_template('bandeiras.html', bandeiras=bandeiras)

@app.route('/entrada/<int:id>', methods=['POST'])
@login_required
def entrada(id):
    quantidade_entrada = int(request.form['quantidade'])
    nome_responsavel = session.get('username', 'Sistema')
    
    conn = get_db_connection()
    produto = conn.execute('SELECT * FROM produtos WHERE id = ?', (id,)).fetchone()
    
    if produto:
        quantidade_antiga = produto['quantidade']
        nova_quantidade = quantidade_antiga + quantidade_entrada
        
        conn.execute('UPDATE produtos SET quantidade = ? WHERE id = ?', (nova_quantidade, id))
        
        # Descrição detalhada do "de para" para a Entrada
        descricao_mudanca = f"• Quantidade em Estoque: de {quantidade_antiga} para {nova_quantidade} (+{quantidade_entrada} adicionados)"
        
        conn.execute('''
            INSERT INTO movimentacoes (produto_id, nome_produto, tipo, quantidade, responsavel, valor_antigo, valor_novo) 
            VALUES (?, ?, 'Entrada', ?, ?, ?, ?)
        ''', (id, produto['nome'], quantidade_entrada, nome_responsavel, f"Estoque anterior: {quantidade_antiga}", descricao_mudanca))
        
        conn.commit()
        flash(f'Entrada de {quantidade_entrada} unidades registrada para {produto["nome"]}.', 'success')
        
    conn.close()
    return redirect(request.referrer or url_for('baixo_estoque'))

@app.route('/retirar/<int:id>', methods=['POST'])
@login_required
def retirar(id):
    quantidade_retirada = int(request.form['quantidade'])
    nome_retirante = session.get('username', 'Sistema')
    
    conn = get_db_connection()
    produto = conn.execute('SELECT * FROM produtos WHERE id = ?', (id,)).fetchone()
    
    if produto and produto['quantidade'] >= quantidade_retirada:
        quantidade_antiga = produto['quantidade']
        nova_quantidade = quantidade_antiga - quantidade_retirada
        
        conn.execute('UPDATE produtos SET quantidade = ? WHERE id = ?', (nova_quantidade, id))
        
        # Descrição detalhada do "de para" para a Saída
        descricao_mudanca = f"• Quantidade em Estoque: de {quantidade_antiga} para {nova_quantidade} (-{quantidade_retirada} retirados)"
        
        conn.execute('''
            INSERT INTO movimentacoes (produto_id, nome_produto, tipo, quantidade, responsavel, valor_antigo, valor_novo) 
            VALUES (?, ?, 'Saída', ?, ?, ?, ?)
        ''', (id, produto['nome'], quantidade_retirada, nome_retirante, f"Estoque anterior: {quantidade_antiga}", descricao_mudanca))
        
        conn.commit()
        flash(f'Saída de {quantidade_retirada} unidades registrada para {produto["nome"]}.', 'success')
    else:
        flash('Quantidade insuficiente em estoque ou produto não encontrado!', 'danger')
        
    conn.close()
    return redirect(request.referrer or url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    conn = get_db_connection()
    
    total_itens = conn.execute('SELECT COUNT(*) FROM produtos').fetchone()[0]
    
    alertas = conn.execute('''
        SELECT COUNT(*) FROM produtos 
        WHERE UPPER(TRIM(categoria)) NOT IN ('UTENSÍLIOS', 'TECIDOS', 'MOBILIÁRIOS', 'DESCARTÁVEIS', 'DESCARTAVEIS')
        AND quantidade <= COALESCE(estoque_minimo, 5)
    ''').fetchone()[0]
    
    ultimas_saidas = conn.execute("SELECT * FROM movimentacoes WHERE tipo = 'Saída' ORDER BY data_hora DESC LIMIT 5").fetchall()
    ultimas_entradas = conn.execute("SELECT * FROM movimentacoes WHERE tipo = 'Entrada' ORDER BY data_hora DESC LIMIT 5").fetchall()
    ultimas_edicoes = conn.execute("SELECT * FROM movimentacoes WHERE tipo = 'Edição' ORDER BY data_hora DESC LIMIT 5").fetchall()
    
    conn.close()
    return render_template('dashboard.html', 
                           total_itens=total_itens, 
                           alertas=alertas, 
                           ultimas_saidas=ultimas_saidas, 
                           ultimas_entradas=ultimas_entradas,
                           ultimas_edicoes=ultimas_edicoes)

@app.route('/bandeiras/editar/<int:id>', methods=['POST'])
@login_required
def editar_bandeira(id):
    imagem = request.form.get('imagem')
    qtd_mastro = request.form.get('qtd_mastro')
    qtd_mesa = request.form.get('qtd_mesa')
    
    conn = get_db_connection()
    conn.execute('''
        UPDATE bandeiras 
        SET imagem = ?, qtd_mastro = ?, qtd_mesa = ?
        WHERE id = ?
    ''', (imagem, qtd_mastro, qtd_mesa, id))
    conn.commit()
    conn.close()
    
    flash('Bandeira atualizada com sucesso!', 'success')
    return redirect(url_for('bandeiras'))

@app.route('/relatorio_movimentacoes', methods=['GET'])
@login_required
def relatorio_movimentacoes():
    tipo = request.args.get('tipo', 'Saída') 
    data_inicio = request.args.get('data_inicio')
    data_h_fim = request.args.get('data_fim')
    
    data_fim = f"{data_h_fim} 23:59:59" if data_h_fim else None
    
    conn = get_db_connection()
    
    query = "SELECT * FROM movimentacoes WHERE tipo = ?"
    params = [tipo]
    
    if data_inicio:
        query += " AND data_hora >= ?"
        params.append(data_inicio + " 00:00:00")
        
    if data_fim:
        query += " AND data_hora <= ?"
        params.append(data_fim)
        
    query += " ORDER BY data_hora DESC"
    
    movimentacoes = conn.execute(query, params).fetchall()
    conn.close()
    
    return render_template('relatorio_pdf.html', 
                           movimentacoes=movimentacoes, 
                           tipo=tipo, 
                           data_inicio=data_inicio, 
                           data_fim=data_h_fim)

if __name__ == '__main__':
    init_db()
    
    ip_local = "127.0.0.1"
    
    info = ServiceInfo(
        "_http._tcp.local.",
        "EstoqueCruz._http._tcp.local.",  
        addresses=[socket.inet_aton("127.0.0.1")],
        port=5000,
        server="estoquecruz.local.",       
    )
    
    zc = Zeroconf()
    try:
        zc.register_service(info)
        print("=====================================================")
        print("🌐 Sistema disponível em: http://estoquecruz.local:5000")
        print("=====================================================")
        app.run(host='0.0.0.0', port=5000, debug=False)
    finally:
        zc.unregister_service(info)
        zc.close()