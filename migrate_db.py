"""Cria o banco local e atualiza bancos antigos com as colunas conhecidas."""

from sqlalchemy import inspect, text

from app import app
from models import db


LEAD_COLUMNS = {
    "rating": "VARCHAR(20) NOT NULL DEFAULT 'N/A'",
    "maps_link": "TEXT NOT NULL DEFAULT ''",
    "site_url": "TEXT NOT NULL DEFAULT ''",
    "insta_url": "TEXT NOT NULL DEFAULT ''",
    "has_site": "VARCHAR(10) NOT NULL DEFAULT 'Não'",
    "has_insta": "VARCHAR(10) NOT NULL DEFAULT 'Não'",
}


def migrate():
    with app.app_context():
        db.create_all()
        inspector = inspect(db.engine)
        if "lead" not in inspector.get_table_names():
            raise RuntimeError("A tabela lead não pôde ser criada.")

        existing = {column["name"] for column in inspector.get_columns("lead")}
        added = []
        with db.engine.begin() as connection:
            for name, definition in LEAD_COLUMNS.items():
                if name not in existing:
                    connection.execute(text(f'ALTER TABLE lead ADD COLUMN "{name}" {definition}'))
                    added.append(name)

        if added:
            print(f"Migração concluída. Colunas adicionadas: {', '.join(added)}")
        else:
            print("Banco atualizado; nenhuma migração pendente.")
        print(f"Banco local: {db.engine.url.database}")


if __name__ == "__main__":
    migrate()
