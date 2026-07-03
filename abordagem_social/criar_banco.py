import pymysql

# Conecta ao MySQL sem especificar o banco
conn = pymysql.connect(
    host='localhost',
    user='root',
    password='root',
    port=3306
)

cursor = conn.cursor()

# Cria o banco seasdb se não existir
cursor.execute("CREATE DATABASE IF NOT EXISTS seasdb CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")

conn.commit()
cursor.close()
conn.close()

print("Banco de dados 'seasdb' criado com sucesso!")
