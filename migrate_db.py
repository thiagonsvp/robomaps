import sqlite3
import os

def migrate():
    # Caminho absoluto para o banco de dados
    db_path = os.path.join(os.getcwd(), 'instance', 'crm.db')
    if not os.path.exists(db_path):
        # Tenta no diretório atual se não estiver em instance (depende de onde o script roda)
        db_path = 'crm_app/instance/crm.db'
        if not os.path.exists(db_path):
            db_path = 'crm.db'

    print(f"Migrando banco em: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    columns_to_add = [
        ('rating', 'TEXT'),
        ('maps_link', 'TEXT'),
        ('site_url', 'TEXT'),
        ('insta_url', 'TEXT')
    ]
    
    for col_name, col_type in columns_to_add:
        try:
            cursor.execute(f"ALTER TABLE lead ADD COLUMN {col_name} {col_type}")
            print(f"Coluna '{col_name}' adicionada.")
        except sqlite3.OperationalError:
            print(f"Coluna '{col_name}' ja existe.")
            
    conn.commit()
    conn.close()

if __name__ == "__main__":
    migrate()
