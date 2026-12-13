# -*- coding: utf-8 -*-
"""
Reuse AI explanations for identical requests, so the free-tier token quota is not spent twice.

The key is a hash of the exact prompt and data sent to the model, so a change in prices, specs
or instructions makes a new key by itself. Memory first, then the feedback database (serverless
instances do not share memory). Every step is best effort: a cache problem never breaks a reply.
Set LLM_CACHE=0 to turn it off.
"""
import datetime
import hashlib
import os

from sqlalchemy import Column, DateTime, String, Text

from app.feedback_db import Base, SessionLocal, engine

_MEMORY = {}
_MEMORY_MAX = 500
_table_ready = False


class ExplainCacheModel(Base):
    __tablename__ = "explain_cache"

    key = Column(String(64), primary_key=True)
    text = Column(Text, nullable=False)
    engine = Column(String(40), nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


def enabled():
    return os.getenv("LLM_CACHE", "1") != "0"


def key_for(prompt, payload_json):
    return hashlib.sha256((prompt + "\x00" + payload_json).encode("utf-8")).hexdigest()


def _ready():
    global _table_ready
    if not _table_ready:
        ExplainCacheModel.__table__.create(bind=engine, checkfirst=True)
        _table_ready = True


def _db_get(key):
    _ready()
    with SessionLocal() as db:
        row = db.get(ExplainCacheModel, key)
        return (row.text, row.engine) if row else None


def _db_put(key, text, engine_name):
    _ready()
    with SessionLocal() as db:
        db.merge(ExplainCacheModel(key=key, text=text, engine=engine_name))
        db.commit()


def get(key):
    if not enabled():
        return None
    if key in _MEMORY:
        return _MEMORY[key]
    try:
        hit = _db_get(key)
    except Exception as e:
        print("[cache] read failed:", repr(e)[:200])
        return None
    if hit:
        _MEMORY[key] = hit
    return hit


def put(key, text, engine_name):
    if not enabled():
        return
    if len(_MEMORY) >= _MEMORY_MAX:
        _MEMORY.clear()
    _MEMORY[key] = (text, engine_name)
    try:
        _db_put(key, text, engine_name)
    except Exception as e:
        print("[cache] write failed:", repr(e)[:200])
