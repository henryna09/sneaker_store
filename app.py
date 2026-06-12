from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from pathlib import Path
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'sneaker_store_secret_key_2024'

def get_db():
    conn = sqlite3.connect(database.db)
    conn.row_factory = sqlite3.Row
    return conn


def obter_colunas(tabela):
    conn = sqlite3.connect(database.db)
    cursor = conn.cursor()
    cursor.execute(f"PRAGMA table_info({tabela})")
    colunas = [row[1] for row in cursor.fetchall()]
    conn.close()
    return colunas


# ==============================================================================
# FUNÇÃO AUTOMÁTICA DE CORREÇÃO DO BANCO (Corrige Usuários e Vendas)
# ==============================================================================
def verificar_e_ajustar_banco():
    print(f"[BANCO] Verificando integridade do banco: {database.db}...")
    conn = sqlite3.connect(database.db)
    cursor = conn.cursor()

    def obter_colunas_internas(tabela):
        cursor.execute(f"PRAGMA table_info({tabela})")
        return [row[1] for row in cursor.fetchall()]

    # 1. CORREÇÃO DA TABELA DE USUÁRIOS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            login TEXT NOT NULL UNIQUE,
            senha TEXT NOT NULL,
            perfil TEXT NOT NULL DEFAULT 'Vendedor',
            ativo INTEGER NOT NULL DEFAULT 1,
            data_cadastro TEXT,
            cpf TEXT,
            telefone TEXT
        )
    ''')

    colunas_usuarios = obter_colunas_internas('usuarios')
    for coluna, tipo in [
        ('nome', "TEXT NOT NULL DEFAULT ''"),
        ('login', "TEXT NOT NULL DEFAULT ''"),
        ('senha', "TEXT NOT NULL DEFAULT ''"),
        ('perfil', "TEXT NOT NULL DEFAULT 'Vendedor'"),
        ('ativo', "INTEGER NOT NULL DEFAULT 1"),
        ('data_cadastro', "TEXT"),
        ('cpf', "TEXT"),
        ('telefone', "TEXT")
    ]:
        if coluna not in colunas_usuarios:
            try:
                cursor.execute(f"ALTER TABLE usuarios ADD COLUMN {coluna} {tipo};")
                print(f"[BANCO] Coluna '{coluna}' injetada na tabela 'usuarios'.")
            except sqlite3.OperationalError:
                pass

    colunas_usuarios = obter_colunas_internas('usuarios')
    if 'email' in colunas_usuarios and 'login' in colunas_usuarios:
        cursor.execute("UPDATE usuarios SET login = email WHERE (login = '' OR login IS NULL) AND email IS NOT NULL")
    if 'nome_completo' in colunas_usuarios and 'nome' in colunas_usuarios:
        cursor.execute("UPDATE usuarios SET nome = nome_completo WHERE (nome = '' OR nome IS NULL) AND nome_completo IS NOT NULL")
    if 'criado_em' in colunas_usuarios and 'data_cadastro' in colunas_usuarios:
        cursor.execute("UPDATE usuarios SET data_cadastro = criado_em WHERE (data_cadastro = '' OR data_cadastro IS NULL) AND criado_em IS NOT NULL")
    if 'senha_hash' in colunas_usuarios and 'senha' in colunas_usuarios:
        cursor.execute("UPDATE usuarios SET senha = senha_hash WHERE (senha = '' OR senha IS NULL) AND senha_hash IS NOT NULL")

    try:
        cursor.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_login ON usuarios(login);')
    except (sqlite3.IntegrityError, sqlite3.OperationalError):
        pass

    # Criar Administrador padrão com e-mail usando SHA-256
    email_adm = "admin@sneakerstore.com"
    senha_padrao = "123456"
   

    try:
        # Se houver uma coluna física chamada 'email', vamos preenchê-la também para evitar restrições de NOT NULL
        campos_insert = ["nome", "login", "senha", "perfil", "ativo", "data_cadastro", "cpf", "telefone"]
        valores_insert = [
            "Administrador Principal",
            email_adm,
            "123456",         # senha
            "Administrador",  # perfil
            1,
            "2026-01-01",
            "000.000.000-00",
            "(00) 00000-0000"
        ]
        if 'email' in colunas_usuarios:
            campos_insert.append('email')
            valores_insert.append(email_adm)
            
        colunas_str = ', '.join(campos_insert)
        placeholders = ', '.join('?' for _ in valores_insert)
        
        cursor.execute(f'''
            INSERT INTO usuarios ({colunas_str})
            VALUES ({placeholders})
        ''', tuple(valores_insert))
        conn.commit()
        print(f"[BANCO] Administrador padrão configurado ({email_adm}).")
    except sqlite3.IntegrityError:
        pass

    # 2. CORREÇÃO DA TABELA DE VENDAS
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vendas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            data_venda TEXT,
            id_cliente TEXT,
            id_usuario INTEGER,
            valor_total REAL,
            forma_pagamento TEXT
        )
    ''')

    colunas_vendas = obter_colunas_internas('vendas')
    for coluna, tipo in [
        ('id_cliente', 'TEXT'),
        ('forma_pagamento', 'TEXT')
    ]:
        if coluna not in colunas_vendas:
            try:
                cursor.execute(f"ALTER TABLE vendas ADD COLUMN {coluna} {tipo};")
                print(f"[BANCO] Coluna '{coluna}' injetada na tabela 'vendas'.")
            except sqlite3.OperationalError:
                pass

    conn.commit()
    conn.close()
    print("[BANCO] Verificação concluída com sucesso!\n")


verificar_e_ajustar_banco()


# ==============================================================================
# FUNÇÕES AUXILIARES E ROTAS DO SISTEMA
# ==============================================================================



# ==============================================================================
# OBETER USUARIO LOGADO
# ==============================================================================
def obter_usuario_logado():
    if 'usuario_id' not in session:
        return None

    conn = get_db()

    try:
        usuario = conn.execute(
            'SELECT * FROM usuarios WHERE id_usuario = ?',
            (session['usuario_id'],)
        ).fetchone()

    except sqlite3.OperationalError as e:
        print("Erro ao buscar usuário:", e)
        usuario = None

    finally:
        conn.close()

    return usuario


@app.route('/')
def index():
    return redirect(url_for('login'))



# ==============================================================================
# LOGIN
# ==============================================================================
@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        login_input = request.form.get('email')
        senha = request.form.get('senha')

        if not login_input or not senha:
            flash('Preencha todos os campos!', 'danger')
            return render_template('login.html')

        conn = get_db()

        try:
            usuario = conn.execute(
                '''
                SELECT *
                FROM usuarios
                WHERE login = ?
                ''',
                (login_input,)
            ).fetchone()

        finally:
            conn.close()

        # DEBUG (IMPORTANTE)
        print("USUARIO ENCONTRADO:", usuario)

        if not usuario:
            flash('Usuário não encontrado!', 'danger')
            return render_template('login.html')

        if usuario['senha'] != senha:
            flash('Senha incorreta!', 'danger')
            return render_template('login.html')

        if usuario['ativo'] == 0:
            flash('Usuário inativo!', 'danger')
            return render_template('login.html')

        session['usuario_id'] = usuario['id_usuario']

        flash(f'Bem-vindo, {usuario["nome"]}!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('login.html')





@app.route('/logout')
def logout():
    session.clear()
    flash('Sessão encerrada com sucesso.', 'success')
    return redirect(url_for('login'))


@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        nome = request.form.get('nome')
        cpf = request.form.get('cpf')
        telefone = request.form.get('telefone')
        email = request.form.get('email')
        senha = request.form.get('senha')
        perfil = request.form.get('perfil', 'Vendedor')

        if not nome or not email or not senha:
            flash('Por favor, preencha os campos obrigatórios (Nome, E-mail e Senha)!', 'danger')
            return render_template('cadastro.html')

        
        conn = get_db()
        try:
            colunas_usuarios = obter_colunas('usuarios')
            campos = []
            valores = []

            if 'nome' in colunas_usuarios:
                campos.append('nome')
                valores.append(nome)
            if 'nome_completo' in colunas_usuarios:
                campos.append('nome_completo')
                valores.append(nome)
            if 'login' in colunas_usuarios:
                campos.append('login')
                valores.append(email)
            if 'email' in colunas_usuarios:
                campos.append('email')
                valores.append(email)
            if 'senha' in colunas_usuarios:
                campos.append('senha')
                valores.append(senha)
          
            if 'perfil' in colunas_usuarios:
                campos.append('perfil')
                valores.append(perfil)
            if 'ativo' in colunas_usuarios:
                campos.append('ativo')
                valores.append(1)
            if 'data_cadastro' in colunas_usuarios:
                campos.append('data_cadastro')
                valores.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            if 'criado_em' in colunas_usuarios and 'data_cadastro' not in colunas_usuarios:
                campos.append('criado_em')
                valores.append(datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
            if 'cpf' in colunas_usuarios:
                campos.append('cpf')
                valores.append(cpf)
            if 'telefone' in colunas_usuarios:
                campos.append('telefone')
                valores.append(telefone)

            if 'login' in colunas_usuarios:
                existente = conn.execute('SELECT id FROM usuarios WHERE login = ?', (email,)).fetchone()
            elif 'email' in colunas_usuarios:
                existente = conn.execute('SELECT id FROM usuarios WHERE email = ?', (email,)).fetchone()
            else:
                existente = None

            if existente:
                flash('Este e-mail já está em uso. Escolha outro!', 'danger')
                return render_template('cadastro.html')

            if not campos:
                raise sqlite3.OperationalError('Estrutura da tabela usuarios inválida')

            placeholders = ', '.join('?' for _ in valores)
            sql_campos = ', '.join(campos)
            conn.execute(f'INSERT INTO usuarios ({sql_campos}) VALUES ({placeholders})', tuple(valores))
            conn.commit()

            flash('Cadastro realizado com sucesso! Faça o seu login abaixo.', 'success')
            return redirect(url_for('login'))
        except sqlite3.Error as e:
            flash(f'Erro no banco de dados ao salvar: {e}', 'danger')
        finally:
            conn.close()

    return render_template('cadastro.html')


@app.route('/dashboard')
def dashboard():
    usuario = obter_usuario_logado()
    if not usuario:
        flash('Faça login para acessar o sistema.', 'danger')
        return redirect(url_for('login'))
    return render_template('dashboard.html', usuario_logado=usuario, modulos=[])


@app.route('/produtos')
def produtos():
    usuario = obter_usuario_logado()
    if not usuario:
        flash('Faça login para acessar o sistema.', 'danger')
        return redirect(url_for('login'))
    return render_template('produtos.html', usuario_logado=usuario, modulos=[])


@app.route('/categorias')
def categorias():
    usuario = obter_usuario_logado()
    if not usuario:
        flash('Faça login para acessar o sistema.', 'danger')
        return redirect(url_for('login'))
    return render_template('categorias.html', usuario_logado=usuario, modulos=[])


@app.route('/vendas')
def vendas():
    usuario = obter_usuario_logado()
    if not usuario:
        flash('Faça login para acessar o sistema.', 'danger')
        return redirect(url_for('login'))

    conn = get_db()
    try:
        rows = conn.execute('''
            SELECT v.*, u.nome as nome_vendedor
            FROM vendas v
            LEFT JOIN usuarios u ON v.id_usuario = u.id
            ORDER BY v.id DESC
        ''').fetchall()
    except sqlite3.OperationalError:
        rows = []
    finally:
        conn.close()

    lista_vendas = []
    for r in rows:
        v = dict(r)
        v['id_venda'] = r['id']
        v['data_venda'] = r['data_venda'] if 'data_venda' in r.keys() else '01/01/2026'
        v['id_cliente'] = r['id_cliente'] if 'id_cliente' in r.keys() else 'Consumidor Final'
        v['id_usuario'] = r['id_usuario'] if 'id_usuario' in r.keys() else usuario['id']
        v['vendedor'] = r['nome_vendedor'] if ('nome_vendedor' in r.keys() and r['nome_vendedor']) else 'Sistema'
        v['valor_total'] = r['valor_total'] if 'valor_total' in r.keys() else 0.0
        v['forma_pagamento'] = r['forma_pagamento'] if 'forma_pagamento' in r.keys() else 'Dinheiro'
        lista_vendas.append(v)

    return render_template('vendas.html', usuario_logado=usuario, modulos=[], vendas=lista_vendas)


@app.route('/usuarios')
def usuarios():
    usuario = obter_usuario_logado()
    if not usuario:
        flash('Faça login para acessar o sistema.', 'danger')
        return redirect(url_for('login'))
    return render_template('usuarios.html', usuario_logado=usuario, modulos=[])


if __name__ == '__main__':
    app.run(debug=True)