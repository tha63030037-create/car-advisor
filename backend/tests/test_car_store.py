# -*- coding: utf-8 -*-
import copy

import pytest

from app import car_store
from app.database import CARS
from app.feedback_db import SessionLocal, engine
from app.matching import CARS_V2


@pytest.fixture
def table(monkeypatch):
    monkeypatch.setenv("CARS_DB", "1")
    car_store.CarModel.__table__.drop(bind=engine, checkfirst=True)
    yield
    car_store.CarModel.__table__.drop(bind=engine, checkfirst=True)


def _files():
    return copy.deepcopy(CARS_V2), copy.deepcopy(CARS)


def _rows():
    with SessionLocal() as db:
        return {r.id: (r.name, r.price) for r in db.query(car_store.CarModel).all()}


def test_off_by_default_on_sqlite(monkeypatch):
    monkeypatch.delenv("CARS_DB", raising=False)
    files, base = _files()
    assert car_store.load(files, base) is files
    assert car_store.source() == "files"


def test_seeds_the_table_and_reads_back_the_same_records(table):
    files, base = _files()
    assert car_store.load(files, base) == CARS_V2
    assert base == CARS  # the older endpoints keep their own values, photos included
    files, base = _files()
    assert car_store.load(files, base) == CARS_V2  # second start: read from the table
    assert base == CARS
    assert len(_rows()) == len(CARS_V2)
    assert car_store.source() == "database"


def test_edit_in_table_is_served_until_the_file_changes(table):
    car_store.load(*_files())
    cid = CARS_V2[0]["id"]
    with SessionLocal() as db:
        db.get(car_store.CarModel, cid).price = 123456
        db.commit()
    files, base = _files()
    assert car_store.load(files, base)[0]["price"] == 123456
    assert next(c for c in base if c["id"] == cid)["price"] == 123456

    files, base = _files()
    files[0]["price"] = 654321
    assert car_store.load(files, base)[0]["price"] == 654321
    assert _rows()[cid][1] == 654321


def test_removed_car_leaves_the_table(table):
    car_store.load(*_files())
    files, base = _files()
    gone = files.pop()["id"]
    car_store.load(files, base)
    assert gone not in _rows()


def test_database_failure_serves_the_files(table, monkeypatch):
    def boom(_):
        raise RuntimeError("down")

    monkeypatch.setattr(car_store, "_sync", boom)
    files, base = _files()
    assert car_store.load(files, base) is files
    assert car_store.source() == "files"
