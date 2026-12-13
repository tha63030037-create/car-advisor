# -*- coding: utf-8 -*-
import os

os.environ["LLM_CACHE"] = "0"  # tests that fake the model must not be served a cached reply
