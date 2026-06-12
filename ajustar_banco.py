import sqlite3
import hashlib

DB_PATH = 'sneaker_store.db'

def ajustar_tabela_usuarios():
    print(f"Conectando ao banco {DB_PATH} para aplicar correções...")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. Adiciona a coluna 'cpf' se ela não existir
    try:
        cursor.execute("ALTER TABLE usuarios ADD COLUMN cpf TEXT;")
        print("[OK] Coluna 'cpf' adicionada com sucesso.")
    except sqlite3.OperationalError:
        print("[AVISO] A coluna 'cpf' já existe no banco.")

    # 2. Adiciona a coluna 'telefone' se ela não existir
    try:
        cursor.execute("ALTER TABLE usuarios ADD COLUMN telefone TEXT;")
        print("[OK] Coluna 'telefone' adicionada com sucesso.")
    except sqlite3.OperationalError:
        print("[AVISO] A coluna 'telefone' já existe no banco.")

    # 3. Insere o usuário administrador padrão utilizando e-mail
    email_adm = "admin@sneakerstore.com"
    senha_padrao = "123456"
    senha_md5 = hashlib.md5(senha_padrao.encode('utf-8')).hexdigest()

    try:
        cursor.execute('''
            INSERT INTO usuarios (nome, login, senha, perfil, ativo, data_cadastro, cpf, telefone)
            VALUES (?, ?, ?, ?, 1, date('now'), ?, ?)
        ''', ("Administrador Principal", email_adm, senha_md5, "Administrador", "000.000.000-00", "(00) 00000-0000"))
        conn.commit()
        print("\n==================================================")
        print("[SUCESSO] Administrador padrão criado com e-mail!")
        print(f"-> E-mail: {email_adm}")
        print(f"-> Senha:  {senha_padrao}")
        print("==================================================")
    except sqlite3.IntegrityError:
        print("\n[AVISO] O e-mail do administrador já está cadastrado.")

    conn.close()

if __name__ == '__main__':
    ajustar_tabela_usuarios()