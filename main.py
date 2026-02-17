
import sys
import argparse
from scraper import GoogleMapsScraper
from data_manager import DataManager
import time
import re

def main():
    parser = argparse.ArgumentParser(description="Agente de Prospecção B2B")
    parser.add_argument("--city", help="Cidade/Região alvo", default="Barra da Tijuca, Rio de Janeiro")
    parser.add_argument("--niche", help="Nicho de mercado", default="Clínicas de Estética")
    parser.add_argument("--output", help="Nome do arquivo de saída", default="leads_prospeccao.xlsx")
    parser.add_argument("--limit", help="Limite de empresas para buscar", type=int, default=200)
    
    args = parser.parse_args()
    
    print(f"=== Agente de Prospecção B2B ===")
    print(f"Buscando por: {args.niche} em {args.city}")
    
    query = f"{args.niche} em {args.city}"
    
    scraper = GoogleMapsScraper()
    
    if scraper.search_business(query):
        print("Busca inicial realizada. Carregando resultados...")
        scraper.scroll_results(max_results=args.limit) 
        
        print("Extraindo dados...")
        raw_data = scraper.extract_data()
        
        if raw_data:
            print(f"{len(raw_data)} empresas encontradas.")
            
            dm = DataManager(filename=args.output)
            formatted_data = []
            
            # Use the centralized formatting logic in DataManager
            formatted_data = dm.format_for_excel(raw_data, args.niche, args.city)
            
            dm.save_data(formatted_data)
        else:
            print("Nenhum dado extraído.")
    else:
        print("Falha na busca.")

    scraper.close()

if __name__ == "__main__":
    main()
