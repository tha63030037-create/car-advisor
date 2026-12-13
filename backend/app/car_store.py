# -*- coding: utf-8 -*-
"""
The car catalogue lives in the `cars` table of the app database (Postgres on the live site).

The files in this repository are the seed: on start-up, new cars and cars whose file data
changed are written to the table; every other row is read back from it, so a value edited in
the database stays until that car is changed in the files. The columns (name, price, body type
and so on) win over the same keys inside `data`.

Every step is best effort: if the database cannot be used, the app serves the files.
CARS_DB=1 / CARS_DB=0 forces it on or off (default: on for Postgres only).
"""
import datetime
import hashlib
import json
import os

from sqlalchemy import JSON, Column, DateTime, Integer, String

from app.feedback_db import IS_SQLITE, Base, SessionLocal, engine

# table column -> key in the car record
COLUMNS = {"name": "name", "brand": "brand", "model": "model", "price": "price",
           "body_type": "bodyType", "fuel_type": "fuelType", "seats": "seats"}

_source = "files"


class CarModel(Base):
    __tablename__ = "cars"

    id = Column(Integer, primary_key=True, autoincrement=False)
    name = Column(String(120), nullable=False)
    brand = Column(String(60), nullable=False, index=True)
    model = Column(String(80), nullable=False)
    price = Column(Integer, nullable=False, index=True)
    body_type = Column(String(20), nullable=False)
    fuel_type = Column(String(20), nullable=False)
    seats = Column(Integer, nullable=False)
    data = Column(JSON, nullable=False)  # the full record, including specs and sources
    file_hash = Column(String(64), nullable=False)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)


def enabled():
    flag = os.getenv("CARS_DB")
    if flag in ("0", "1"):
        return flag == "1"
    return not IS_SQLITE


def source():
    """Where the running app got its cars from, for the health check."""
    return _source


def _hash(car):
    text = json.dumps(car, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _sync(file_cars):
    CarModel.__table__.create(bind=engine, checkfirst=True)
    out = []
    with SessionLocal() as db:
        rows = {r.id: r for r in db.query(CarModel).all()}
        for car in file_cars:
            digest = _hash(car)
            row = rows.pop(car["id"], None)
            if row is not None and row.file_hash == digest:
                record = dict(row.data)
                record.update({key: getattr(row, col) for col, key in COLUMNS.items()})
                out.append(record)
                continue
            if row is None:
                row = CarModel(id=car["id"])
                db.add(row)
            for col, key in COLUMNS.items():
                setattr(row, col, car[key])
            row.data = car
            row.file_hash = digest
            row.updated_at = datetime.datetime.utcnow()
            out.append(car)
        for stale in rows.values():  # no longer in the catalogue
            db.delete(stale)
        db.commit()
    return out


def load(file_cars, base_cars):
    """Return the catalogue from the table. Values edited there are also copied onto
    `base_cars` in place (the same dicts the older endpoints read)."""
    global _source
    _source = "files"
    if not enabled():
        return file_cars
    try:
        cars = _sync(file_cars)
    except Exception as e:
        print("[cars] database unavailable, serving the files:", repr(e)[:200])
        return file_cars
    _source = "database"
    # only what differs from the files: the merged record holds other values (such as the
    # photo set) that the older endpoints must not receive
    edited = {f["id"]: (f, c) for f, c in zip(file_cars, cars) if f != c}
    for base in base_cars:
        if base["id"] in edited:
            before, record = edited[base["id"]]
            base.update({k: record[k] for k in base if k in record and record[k] != before.get(k)})
    return cars
