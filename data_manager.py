
import pandas as pd
import os
from datetime import datetime
from urllib.parse import quote

class DataManager:
    def __init__(self, filename="leads_prospeccao.xlsx"):
        self.filename = filename
        self.columns = [
            "Data da Coleta", "Nome da Empresa", "Segmento", "Endereço", "Cidade", 
            "Telefone/WhatsApp", "Tipo de Telefone", "Possui Site?", "Possui Instagram?", 
            "Nível de Presença Digital", "Link WhatsApp", 
            "Status de Contato", "Resposta do Lead", "Observações"
        ]
        
    def load_data(self):
        if os.path.exists(self.filename):
            try:
                return pd.read_excel(self.filename)
            except Exception as e:
                print(f"Erro ao ler arquivo: {e}")
                return pd.DataFrame(columns=self.columns)
        else:
            return pd.DataFrame(columns=self.columns)

    def save_data(self, new_data_list):
        df_current = self.load_data()
        
        # Prepare new data
        clean_new_data = []
        known_names = set(df_current['Nome da Empresa'].dropna().astype(str).values)
        for item in new_data_list:
            # Basic deduplication by Name
            name = str(item['Nome da Empresa'])
            if name in known_names:
                continue
            clean_new_data.append(item)
            known_names.add(name)
            
        if not clean_new_data:
            print("Nenhum dado novo para salvar.")
            return

        df_new = pd.DataFrame(clean_new_data)
        
        # Concatenate
        df_final = pd.concat([df_current, df_new], ignore_index=True)
        
        # Save
        try:
            df_final.to_excel(self.filename, index=False)
            print(f"{len(clean_new_data)} novos leads salvos em {self.filename}")
        except Exception as e:
            print(f"Erro ao salvar arquivo: {e}")

    def format_for_excel(self, raw_data, segment, city):
        """Standardizes raw scraper data into Excel columns"""
        formatted = []
        import re
        for item in raw_data:
            raw = item.get('raw_text', '')
            
            # Phone extraction & cleaning
            phone = "N/A"
            phone_type = "Fixo/Indefinido" # New internal flag
            
            # Matches formats like: (11) 99999-9999, 11 99999 9999, +55 11 ...
            phone_match = re.search(r'(?:\+55\s?)?\(?(\d{2})\)?\s?(\d{4,5})[-.\s]?(\d{4})', raw)
            
            if phone_match:
                ddd, part1, part2 = phone_match.groups()
                full_phone = f"{ddd}{part1}{part2}"
                
                # Check if mobile (starts with 9 and has 9 digits in the number part, so 11 total with DDD)
                if len(part1) == 5 and part1.startswith('9'):
                    phone = f"({ddd}) {part1}-{part2}"
                    phone_type = "Celular"
                else:
                    phone = f"({ddd}) {part1}-{part2}"
                    phone_type = "Fixo"

            # Heuristics for digital presence
            has_site = "Sim" if "Website" in raw or ".com" in raw or "site" in raw.lower() else "Não"
            has_insta = "Sim" if "instagram" in raw.lower() else "Não"
            
            # Presence Score
            presence = "Fraco"
            if has_site == "Sim" and has_insta == "Sim":
                presence = "Forte"
            elif has_site == "Sim" or has_insta == "Sim":
                presence = "Médio"
            
            # WhatsApp Link Generation (Only for Mobiles)
            wa_link = ""
            if phone_type == "Celular":
                clean_phone = re.sub(r'[^0-9]', '', phone)
                msg = f"Olá, vi que vocês trabalham com {segment} e notei oportunidades no digital. Podemos falar?"
                wa_link = f"https://wa.me/55{clean_phone}?text={quote(msg)}"
            else:
                 # FILTER: Skip if not mobile
                 continue

            # Address Extraction (Simple Heuristic)
            # Usually address is the line containing empty space and comma, or after the rating
            address = "Não identificado"
            lines = raw.split('\n')
            for line in lines:
                # Basic check for address-like structure (e.g., "Av. Americas, 500" or similar)
                # Filtering out phone lines, simple names, or status/rating
                if ',' in line and not re.search(r'\d{4,5}-\d{4}', line) and len(line) > 10:
                    # Avoid lines that are just open status
                    if "Aberto" not in line and "Fechado" not in line and "visuali" not in line:
                         address = line
                         break
            
            row = {
                "Data da Coleta": datetime.now().strftime("%Y-%m-%d"),
                "Nome da Empresa": item.get('nome', 'N/A'),
                "Segmento": segment,
                "Endereço": address,
                "Cidade": city,
                "Telefone/WhatsApp": phone,
                "Tipo de Telefone": phone_type, # New column for clarity
                "Possui Site?": has_site,
                "Possui Instagram?": has_insta,
                "Nível de Presença Digital": presence,
                "Link WhatsApp": wa_link,
                "Status de Contato": "Pendente",
                "Resposta do Lead": "",
                "Observações": "Extraído automaticamente."
            }
            formatted.append(row)
        return formatted

    def _extract_phone(self, text):
        # Placeholder for regex phone extraction
        import re
        # Look for patterns like (XX) XXXX-XXXX or XX XXXXX-XXXX
        phone_pattern = re.compile(r'\(?\d{2}\)?\s?\d{4,5}-?\d{4}')
        match = phone_pattern.search(text)
        return match.group(0) if match else "N/A"
