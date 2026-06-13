from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from src.config import Settings


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    url_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(500))
    company: Mapped[str] = mapped_column(String(500))
    url: Mapped[str] = mapped_column(Text)
    location: Mapped[str | None] = mapped_column(String(500))
    description: Mapped[str | None] = mapped_column(Text)
    posted_at: Mapped[str | None] = mapped_column(String(100))
    job_board: Mapped[str] = mapped_column(String(50), default="greenhouse")
    scraped_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Populated after Claude ranking
    claude_score: Mapped[float | None] = mapped_column(Float)
    claude_reasoning: Mapped[str | None] = mapped_column(Text)
    draft_subject: Mapped[str | None] = mapped_column(Text)
    draft_body: Mapped[str | None] = mapped_column(Text)
    ranked_at: Mapped[datetime | None] = mapped_column(DateTime)

    # User-managed application tracking
    applied_date: Mapped[str | None] = mapped_column(String(20))
    applied_status: Mapped[str] = mapped_column(String(20), default="pending")


def init_db(settings: Settings) -> sessionmaker[Session]:
    kwargs: dict = {}
    if settings.database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    engine = create_engine(settings.database_url, **kwargs)
    Base.metadata.create_all(engine)
    return sessionmaker(engine, expire_on_commit=False)


def get_existing_hashes(session: Session) -> set[str]:
    return {row for (row,) in session.execute(select(Job.url_hash))}
