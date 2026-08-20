"""Remove leads órfãos de um banco legado."""

from sqlalchemy import select

from app import app
from models import Lead, SearchHistory, db


def clean():
    with app.app_context():
        orphaned = Lead.query.filter(
            ~Lead.search_id.in_(select(SearchHistory.id))
        ).delete(synchronize_session=False)
        db.session.commit()
        print(f"Limpeza concluída. {orphaned} lead(s) órfão(s) removido(s).")


if __name__ == "__main__":
    clean()
