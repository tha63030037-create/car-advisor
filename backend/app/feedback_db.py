# -*- coding: utf-8 -*-
import datetime
import os
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    Float,
    Boolean,
    DateTime,
    JSON,
)
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool


def resolve_database_url(env=None):
    """
    Where feedback and search logs are stored.
    1. FEEDBACK_DATABASE_URL (explicit override)
    2. DATABASE_URL / POSTGRES_URL (set automatically when a Neon or Supabase
       Postgres database is connected to the Vercel project)
    3. local SQLite file (development; on Vercel /tmp is wiped when the instance recycles)
    """
    env = os.environ if env is None else env
    url = ""
    for name in ("FEEDBACK_DATABASE_URL", "DATABASE_URL", "POSTGRES_URL"):
        url = (env.get(name) or "").strip()
        if url:
            break
    if not url:
        return "sqlite:///./feedback.db"
    # a /tmp SQLite override loses data on Vercel: prefer a connected Postgres if there is one
    if url.startswith("sqlite") and "/tmp/" in url:
        for name in ("DATABASE_URL", "POSTGRES_URL"):
            pg = (env.get(name) or "").strip()
            if pg.startswith(("postgres://", "postgresql://", "postgresql+")):
                url = pg
                break
    if url.startswith(("postgres://", "postgresql://")) and "?" in url:
        # drop query params libpq does not know (Vercel's Supabase URL adds supa=base-pooler.x)
        from urllib.parse import parse_qsl, urlencode
        base, _, query = url.partition("?")
        known = {"sslmode", "sslrootcert", "sslcert", "sslkey", "connect_timeout",
                 "application_name", "options", "target_session_attrs", "channel_binding"}
        kept = [(k, v) for k, v in parse_qsl(query) if k in known]
        url = base + ("?" + urlencode(kept) if kept else "")
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


DATABASE_URL = resolve_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")


def db_backend():
    """Short, secret-free description for health checks."""
    if IS_SQLITE:
        return "sqlite-tmp" if "/tmp/" in DATABASE_URL else "sqlite"
    return "postgres"


if IS_SQLITE:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    # serverless: no pooled connections kept between invocations
    # prepare_threshold=None: safe behind Supabase/Neon poolers (pgbouncer transaction mode)
    engine = create_engine(DATABASE_URL, poolclass=NullPool, pool_pre_ping=True,
                           connect_args={"prepare_threshold": None})

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class FeedbackModel(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    kind = Column(String(30), nullable=False, index=True)  # "rating" | "unclear_question" | "full_form"
    session_id = Column(String(64), nullable=False, index=True)
    rating = Column(Integer, nullable=True)  # 1/0 for inline rating; 1..5 for full form
    reasons = Column(JSON, nullable=True)  # List[str]
    message = Column(Text, nullable=True)  # Reason text or full message
    purchased_car = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)
    quiz_answers = Column(JSON, nullable=True)
    recommended_car_id = Column(Integer, nullable=True)
    top3 = Column(JSON, nullable=True)
    match_score = Column(Float, nullable=True)
    source = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False, index=True)
    app_version = Column(String(30), default="1.0.0")
    consent = Column(Boolean, default=False)
    category_ratings = Column(JSON, nullable=True)  # Dict[str, int] e.g. {"accuracy": 5, "tco": 4, "quiz": 5, "checklist": 4, "overall": 5}


class SearchLogModel(Base):
    """
    One row per ranking a user asked for (anonymous: random browser id, no name/email/IP).
    Used for the IS report: what budgets, uses and card weights people chose, and what came first.
    """
    __tablename__ = "search_log"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False, index=True)
    session_id = Column(String(64), nullable=True, index=True)
    source = Column(String(30), nullable=True)  # "form" | "chat" | ...
    budget = Column(Integer, nullable=True)
    budget_stretch = Column(Float, nullable=True)
    payment = Column(String(20), nullable=True)
    monthly_income = Column(Integer, nullable=True)
    lifestyles = Column(JSON, nullable=True)
    body_preferred = Column(JSON, nullable=True)
    fuel_preferred = Column(JSON, nullable=True)
    filters = Column(JSON, nullable=True)  # brand_only / brand_exclude / seats_min / fuel_only ...
    priorities = Column(JSON, nullable=True)
    passed_filters = Column(Integer, nullable=True)
    top1_id = Column(Integer, nullable=True)
    top1_name = Column(String(255), nullable=True)
    top1_score = Column(Float, nullable=True)
    top3 = Column(JSON, nullable=True)
    app_version = Column(String(30), default="1.0.0")


class ResultClickModel(Base):
    """
    One row per click on a recommended car after the ranking was shown (anonymous).
    Answers the IS validation question "do people open the cars the engine ranks first?"
    (share of clicks on rank 1 / top 3).
    """
    __tablename__ = "result_click"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False, index=True)
    session_id = Column(String(64), nullable=True, index=True)
    source = Column(String(30), nullable=True)  # "steps" | "quick" | "chat" | ... | "car_page" | "browse" (not ranked)
    search_id = Column(Integer, nullable=True, index=True)  # search_log.id of the ranking that was shown
    car_id = Column(Integer, nullable=False)
    car_name = Column(String(255), nullable=True)
    rank = Column(Integer, nullable=False)  # 0 = not from a ranking (source "browse")
    action = Column(String(30), nullable=False)  # detail | official | score | showroom | compare | chat_pick
    app_version = Column(String(30), default="1.0.0")


def init_db():
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as e:  # a DB outage must not stop the car API from starting
        print(f"[feedback_db] create_all failed: {type(e).__name__}")
        return
    # Ensure backward-compatible column addition for SQLite
    try:
        with engine.connect() as conn:
            conn.execute(
                # Use raw SQL to add column if it does not already exist
                __import__("sqlalchemy").text("ALTER TABLE feedback ADD COLUMN category_ratings JSON")
            )
            conn.commit()
    except Exception:
        # Column already exists or table freshly created
        pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
