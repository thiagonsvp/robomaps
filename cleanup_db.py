import sys
import os

# Caminho para a pasta crm_app
base_path = os.path.join(os.getcwd(), 'crm_app')
sys.path.append(base_path)

from app import app, db
from models import Lead, SearchHistory

def clean():
    with app.app_context():
        # Busca IDs de pesquisas que existem
        valid_ids = [s.id for s in SearchHistory.query.all()]
        
        # Deleta leads que nao pertencem a nenhuma pesquisa valida
        orphaned = Lead.query.filter(~Lead.search_id.in_(valid_ids)).delete(synchronize_session=False)
        db.session.commit()
        print(f"Limpeza concluída. {orphaned} leads órfãos foram removidos do banco de dados.")

if __name__ == "__main__":
    clean()
