from flask import Flask, render_template, request, jsonify, redirect, url_for
from models import db, SearchHistory, Lead
import threading
import sys
import os

# Add parent directory to path to import scraper
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from scraper import GoogleMapsScraper
import re
import time

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///crm.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# Removed deprecated before_first_request
# Tables will be created in main block

import pandas as pd
from fpdf import FPDF
import io
from flask import send_file, Response

@app.route('/')
def index():
    return redirect(url_for('search_page'))

@app.route('/search', methods=['GET', 'POST'])
def search_page():
    if request.method == 'POST':
        city = request.form.get('city')
        niche = request.form.get('niche')
        limit = int(request.form.get('limit', 200)) # Default 200 if not sent
        
        # Create Search Record
        new_search = SearchHistory(city=city, niche=niche, status="Em Andamento")
        db.session.add(new_search)
        db.session.commit()
        
        # Start Scraping in Background Thread
        thread = threading.Thread(target=run_scraper, args=(new_search.id, city, niche, limit))
        thread.start()
        
        return redirect(url_for('history'))
        
    return render_template('search.html')

@app.route('/history')
def history():
    searches = SearchHistory.query.order_by(SearchHistory.date.desc()).all()
    return render_template('history.html', searches=searches)

@app.route('/delete_searches', methods=['POST'])
def delete_searches():
    ids = request.form.getlist('search_ids')
    if ids:
        # Usar delete individual para garantir que o SQLAlchemy dispare o cascade (excluir leads)
        for search_id in ids:
            search = SearchHistory.query.get(search_id)
            if search:
                db.session.delete(search)
        db.session.commit()
    return redirect(url_for('history'))

@app.route('/leads/<int:search_id>', methods=['GET'])
def view_leads(search_id):
    search = SearchHistory.query.get_or_404(search_id)
    query = request.args.get('q', '')
    
    if query:
        leads = Lead.query.filter(
            Lead.search_id == search_id,
            (Lead.name.contains(query)) | (Lead.phone.contains(query))
        ).all()
    else:
        leads = Lead.query.filter_by(search_id=search_id).all()
        
    return render_template('leads_list.html', search=search, leads=leads, query=query)

@app.route('/export/xlsx/<int:search_id>')
def export_xlsx(search_id):
    leads = Lead.query.filter_by(search_id=search_id).all()
    data = [{
        "Nome": l.name, "Telefone": l.phone, "Endereço": l.address,
        "Site": l.has_site, "Instagram": l.has_insta, "Link WhatsApp": l.wa_link
    } for l in leads]
    
    df = pd.DataFrame(data)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False)
    output.seek(0)
    
    return send_file(output, download_name=f"leads_{search_id}.xlsx", as_attachment=True)

@app.route('/export/csv/<int:search_id>')
def export_csv(search_id):
    leads = Lead.query.filter_by(search_id=search_id).all()
    # User requested: Nome; Telefone
    data = [[l.name, l.phone] for l in leads]
    
    import csv
    output = io.StringIO()
    writer = csv.writer(output, delimiter=';')
    writer.writerow(['Nome', 'Telefone'])
    writer.writerows(data)
    
    output_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
    output.close()
    
    return send_file(output_bytes, download_name=f"leads_{search_id}.csv", as_attachment=True, mimetype='text/csv')

@app.route('/export/pdf/<int:search_id>')
def export_pdf(search_id):
    leads = Lead.query.filter_by(search_id=search_id).all()
    search = SearchHistory.query.get(search_id)
    
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Arial", size=12)
    pdf.cell(200, 10, txt=f"Relatório de Leads: {search.niche} - {search.city}", ln=True, align='C')
    pdf.ln(10)
    
    for lead in leads:
        pdf.set_font("Arial", 'B', 10)
        pdf.cell(0, 10, txt=f"Empresa: {lead.name}", ln=True)
        pdf.set_font("Arial", size=10)
        pdf.cell(0, 10, txt=f"Tel: {lead.phone} | End: {lead.address}", ln=True)
        pdf.cell(0, 10, txt=f"Site: {lead.has_site} | Insta: {lead.has_insta}", ln=True)
        pdf.ln(5)
        
    output = io.BytesIO(pdf.output(dest='S').encode('latin-1', 'replace')) # Encode to bytes
    output.seek(0)
    
    return send_file(output, download_name=f"leads_{search_id}.pdf", as_attachment=True)

def run_scraper(search_id, city, niche, limit):
    """Background task to run scraper"""
    with app.app_context():
        search = SearchHistory.query.get(search_id)
        try:
            query = f"{niche} em {city}"
            # Headless Mode is now Enabled by default for background tasks!
            scraper = GoogleMapsScraper(headless=True)
            
            if scraper.search_business(query):
                scraper.scroll_results(max_results=limit)
                raw_data = scraper.extract_data()
                
                count = 0
                for item in raw_data:
                    # Logic duplicated from DataManager (simplified)
                    raw = item.get('raw_text', '')
                    phone = "N/A"
                    phone_match = re.search(r'(?:\+55\s?)?\(?(\d{2})\)?\s?(\d{4,5})[-.\s]?(\d{4})', raw)
                    
                    if phone_match:
                        ddd, part1, part2 = phone_match.groups()
                        # Only mobiles logic
                        if len(part1) == 5 and part1.startswith('9'): 
                            phone = f"({ddd}) {part1}-{part2}"
                            clean = f"{ddd}{part1}{part2}"
                            wa_link = f"https://wa.me/55{clean}"
                            
                            # Extraction from raw string (clean up)
                            address = "Não identificado"
                            lines = raw.split('\n')
                            for line in lines:
                                if ',' in line and len(line) > 10 and "Aberto" not in line and "Fechado" not in line:
                                    address = line
                                    break

                            # Site and Insta logic
                            site_url = item.get('site_url', '')
                            insta_url = ""
                            if "instagram.com" in raw.lower() or "instagram.com" in site_url.lower():
                                has_insta = "Sim"
                                # Try to extract insta link if in raw text
                                insta_match = re.search(r'instagram\.com/[a-zA-Z0-9._]+', raw)
                                if insta_match:
                                    insta_url = "https://" + insta_match.group(0)
                            else:
                                has_insta = "Não"

                            # Verificacao de duplicatas dentro desta busca especifica
                            existing = Lead.query.filter_by(search_id=search_id, phone=phone).first()
                            if not existing:
                                lead = Lead(
                                    search_id=search_id,
                                    name=item.get('nome', 'N/A'),
                                    rating=item.get('rating', 'N/A'),
                                    phone=phone,
                                    wa_link=wa_link,
                                    address=address,
                                    maps_link=item.get('maps_link', ''),
                                    site_url=site_url,
                                    insta_url=insta_url,
                                    has_site="Sim" if site_url else "Não",
                                    has_insta=has_insta
                                )
                                db.session.add(lead)
                                count += 1
                
                search.status = "Concluído"
                search.leads_count = count
                db.session.commit()
            scraper.close()
        except Exception as e:
            search.status = f"Erro: {str(e)}"
            db.session.commit()
            print(f"Erro no scraper: {e}")

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)
