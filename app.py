import csv
import io
import os
import re
import secrets
import threading
from pathlib import Path

import pandas as pd
from flask import Flask, redirect, render_template, request, send_file, url_for
from flask_wtf.csrf import CSRFProtect
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from dotenv import load_dotenv
from sqlalchemy import event
from sqlalchemy.engine import Engine

from models import Lead, SearchHistory, db
from scraper import GoogleMapsScraper


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
scrape_lock = threading.Lock()
csrf = CSRFProtect()


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, _connection_record):
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def create_app(test_config=None):
    app = Flask(__name__, instance_path=str(BASE_DIR / "instance"))
    app.config.from_mapping(
        SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///crm.db"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_SCRAPE_RESULTS=500,
    )
    if test_config:
        app.config.update(test_config)

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    db.init_app(app)
    csrf.init_app(app)
    register_routes(app)

    with app.app_context():
        db.create_all()

    return app


def register_routes(app):
    @app.get("/")
    def index():
        recent_searches = SearchHistory.query.order_by(SearchHistory.date.desc()).limit(10).all()
        total_leads = db.session.query(db.func.count(Lead.id)).scalar() or 0
        total_searches = db.session.query(db.func.count(SearchHistory.id)).scalar() or 0
        completed_searches = SearchHistory.query.filter_by(status="Concluído").count()
        niche_totals = (
            db.session.query(SearchHistory.niche, db.func.sum(SearchHistory.leads_count))
            .group_by(SearchHistory.niche)
            .order_by(db.func.sum(SearchHistory.leads_count).desc())
            .limit(8)
            .all()
        )
        search_labels = [niche for niche, _total in niche_totals]
        search_data = [int(total or 0) for _niche, total in niche_totals]
        return render_template(
            "index.html",
            recent_searches=recent_searches,
            total_leads=total_leads,
            total_searches=total_searches,
            completed_searches=completed_searches,
            latest_search=recent_searches[0] if recent_searches else None,
            search_labels=search_labels,
            search_data=search_data,
        )

    @app.route("/search", methods=["GET", "POST"])
    def search_page():
        if request.method == "GET":
            return render_template("search.html")

        city = (request.form.get("city") or "").strip()
        niche = (request.form.get("niche") or "").strip()
        try:
            limit = int(request.form.get("limit", 100))
        except (TypeError, ValueError):
            return render_template("search.html", error="Informe um limite numérico válido."), 400

        if not city or not niche:
            return render_template("search.html", error="Cidade e nicho são obrigatórios."), 400
        if not 1 <= limit <= app.config["MAX_SCRAPE_RESULTS"]:
            return render_template(
                "search.html",
                error=f"O limite deve estar entre 1 e {app.config['MAX_SCRAPE_RESULTS']}.",
            ), 400

        new_search = SearchHistory(city=city, niche=niche, status="Na fila")
        db.session.add(new_search)
        db.session.commit()

        thread = threading.Thread(
            target=run_scraper,
            args=(app, new_search.id, city, niche, limit),
            name=f"scrape-{new_search.id}",
            daemon=True,
        )
        thread.start()
        return redirect(url_for("history"))

    @app.get("/history")
    def history():
        searches = SearchHistory.query.order_by(SearchHistory.date.desc()).all()
        return render_template("history.html", searches=searches)

    @app.post("/delete_searches")
    def delete_searches():
        ids = []
        for value in request.form.getlist("search_ids"):
            try:
                ids.append(int(value))
            except ValueError:
                continue
        if ids:
            searches = SearchHistory.query.filter(SearchHistory.id.in_(ids)).all()
            for search in searches:
                db.session.delete(search)
            db.session.commit()
        return redirect(url_for("history"))

    @app.get("/leads/<int:search_id>")
    def view_leads(search_id):
        search = db.get_or_404(SearchHistory, search_id)
        query = (request.args.get("q") or "").strip()
        leads_query = Lead.query.filter_by(search_id=search_id)
        if query:
            leads_query = leads_query.filter(
                Lead.name.contains(query) | Lead.phone.contains(query)
            )
        leads = leads_query.order_by(Lead.name).all()
        return render_template("leads_list.html", search=search, leads=leads, query=query)

    @app.get("/export/xlsx/<int:search_id>")
    def export_xlsx(search_id):
        search = db.get_or_404(SearchHistory, search_id)
        leads = Lead.query.filter_by(search_id=search.id).order_by(Lead.name).all()
        dataframe = pd.DataFrame(export_rows(leads))
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            dataframe.to_excel(writer, index=False, sheet_name="Leads")
        output.seek(0)
        return send_file(output, download_name=f"leads_{search_id}.xlsx", as_attachment=True)

    @app.get("/export/csv/<int:search_id>")
    def export_csv(search_id):
        search = db.get_or_404(SearchHistory, search_id)
        leads = Lead.query.filter_by(search_id=search.id).order_by(Lead.name).all()
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(["Nome", "Telefone", "Endereço", "Site", "Instagram", "WhatsApp"])
        for lead in leads:
            writer.writerow(
                [lead.name, lead.phone, lead.address, lead.site_url, lead.insta_url, lead.wa_link]
            )
        payload = io.BytesIO(output.getvalue().encode("utf-8-sig"))
        return send_file(
            payload,
            download_name=f"leads_{search_id}.csv",
            as_attachment=True,
            mimetype="text/csv; charset=utf-8",
        )

    @app.get("/export/pdf/<int:search_id>")
    def export_pdf(search_id):
        search = db.get_or_404(SearchHistory, search_id)
        leads = Lead.query.filter_by(search_id=search.id).order_by(Lead.name).all()
        pdf = FPDF()
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 14)
        pdf.multi_cell(
            0,
            8,
            pdf_text(f"Relatório de Leads: {search.niche} - {search.city}"),
            align="C",
            new_x=XPos.LMARGIN,
            new_y=YPos.NEXT,
        )
        pdf.ln(4)
        for lead in leads:
            pdf.set_font("Helvetica", "B", 10)
            pdf.multi_cell(0, 6, pdf_text(f"Empresa: {lead.name}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_font("Helvetica", size=9)
            pdf.multi_cell(0, 5, pdf_text(f"Telefone: {lead.phone}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.multi_cell(0, 5, pdf_text(f"Endereço: {lead.address}"), new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.multi_cell(
                0,
                5,
                pdf_text(f"Site: {lead.site_url or 'Não'} | Instagram: {lead.insta_url or 'Não'}"),
                new_x=XPos.LMARGIN,
                new_y=YPos.NEXT,
            )
            pdf.ln(3)
        payload = io.BytesIO(bytes(pdf.output()))
        return send_file(payload, download_name=f"leads_{search_id}.pdf", as_attachment=True)


def export_rows(leads):
    columns = ["Nome", "Telefone", "Endereço", "Site", "Instagram", "Link WhatsApp"]
    if not leads:
        return pd.DataFrame(columns=columns)
    return [
        {
            "Nome": lead.name,
            "Telefone": lead.phone,
            "Endereço": lead.address,
            "Site": lead.site_url,
            "Instagram": lead.insta_url,
            "Link WhatsApp": lead.wa_link,
        }
        for lead in leads
    ]


def pdf_text(value):
    return str(value).encode("latin-1", "replace").decode("latin-1")


def run_scraper(app, search_id, city, niche, limit, scraper_factory=GoogleMapsScraper):
    scraper = None
    with scrape_lock, app.app_context():
        search = db.session.get(SearchHistory, search_id)
        if search is None:
            return
        search.status = "Em Andamento"
        db.session.commit()

        try:
            scraper = scraper_factory(headless=True)
            if not scraper.search_business(f"{niche} em {city}"):
                raise RuntimeError("não foi possível abrir os resultados do Google Maps")

            scraper.scroll_results(max_results=limit)
            raw_data = scraper.extract_data(max_results=limit)
            seen_phones = set()
            count = 0

            for item in raw_data:
                raw = item.get("raw_text", "")
                phone = normalize_mobile_phone(item.get("phone") or raw)
                if not phone or phone in seen_phones:
                    continue
                seen_phones.add(phone)

                clean_phone = re.sub(r"\D", "", phone)
                discovered_url = item.get("site_url", "") or ""
                insta_url = extract_instagram(item.get("insta_url", "") or raw or discovered_url)
                site_url = "" if "instagram.com" in discovered_url.lower() else discovered_url
                lead = Lead(
                    search_id=search_id,
                    name=item.get("nome") or "N/A",
                    rating=item.get("rating") or "N/A",
                    phone=phone,
                    wa_link=f"https://wa.me/55{clean_phone}",
                    address=item.get("address") or extract_address(raw),
                    maps_link=item.get("maps_link") or "",
                    site_url=site_url,
                    insta_url=insta_url,
                    has_site="Sim" if site_url else "Não",
                    has_insta="Sim" if insta_url else "Não",
                )
                db.session.add(lead)
                count += 1

            search.status = "Concluído"
            search.leads_count = count
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            search = db.session.get(SearchHistory, search_id)
            if search:
                message = str(exc).strip() or exc.__class__.__name__
                search.status = f"Erro: {message[:450]}"
                db.session.commit()
            app.logger.exception("Erro na busca %s", search_id)
        finally:
            if scraper is not None:
                try:
                    scraper.close()
                except Exception:
                    app.logger.exception("Erro ao fechar o navegador da busca %s", search_id)
            db.session.remove()


def normalize_mobile_phone(value):
    match = re.search(r"(?:\+?55\s*)?\(?([1-9]\d)\)?\s*(9\d{4})[-.\s]?(\d{4})", value or "")
    if not match:
        return ""
    ddd, first, last = match.groups()
    return f"({ddd}) {first}-{last}"


def extract_address(raw):
    for line in (raw or "").splitlines():
        if "," in line and len(line) > 10 and not re.search(r"\d{4,5}-\d{4}", line):
            if not any(word in line.lower() for word in ("aberto", "fechado", "visualiza")):
                return line.strip()
    return "Não identificado"


def extract_instagram(value):
    match = re.search(r"(?:https?://)?(?:www\.)?instagram\.com/[A-Za-z0-9._]+", value or "", re.I)
    return f"https://{match.group(0).removeprefix('https://').removeprefix('http://')}" if match else ""


app = create_app()


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=False,
        threaded=True,
    )
