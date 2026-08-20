from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class SearchHistory(db.Model):
    __tablename__ = "search_history"

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    city = db.Column(db.String(160), nullable=False)
    niche = db.Column(db.String(160), nullable=False)
    status = db.Column(db.String(500), nullable=False, default="Na fila")
    leads_count = db.Column(db.Integer, nullable=False, default=0)

    leads = db.relationship(
        "Lead",
        back_populates="search",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Lead(db.Model):
    __tablename__ = "lead"
    __table_args__ = (
        db.UniqueConstraint("search_id", "phone", name="uq_lead_search_phone"),
    )

    id = db.Column(db.Integer, primary_key=True)
    search_id = db.Column(
        db.Integer,
        db.ForeignKey("search_history.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name = db.Column(db.String(300), nullable=False, default="N/A")
    rating = db.Column(db.String(20), nullable=False, default="N/A")
    phone = db.Column(db.String(40), nullable=False)
    wa_link = db.Column(db.Text, nullable=False, default="")
    address = db.Column(db.Text, nullable=False, default="Não identificado")
    maps_link = db.Column(db.Text, nullable=False, default="")
    site_url = db.Column(db.Text, nullable=False, default="")
    insta_url = db.Column(db.Text, nullable=False, default="")
    has_site = db.Column(db.String(10), nullable=False, default="Não")
    has_insta = db.Column(db.String(10), nullable=False, default="Não")

    search = db.relationship("SearchHistory", back_populates="leads")
