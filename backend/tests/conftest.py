# -*- coding: utf-8 -*-
import os

os.environ["LLM_CACHE"] = "0"  # tests that fake the model must not be served a cached reply

import pytest


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    from app import ratelimit
    ratelimit._hits.clear()
    yield
