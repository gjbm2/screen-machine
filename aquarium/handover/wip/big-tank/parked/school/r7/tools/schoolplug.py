"""pytest -p schoolplug: the tests on my side copy (SCHOOL_COPY=n5) and not the tree's files"""
import os, sys, importlib.util
from load import load, here
load(os.environ["SCHOOL_COPY"])
import aquarium.service.tests as T
d = here / os.environ["SCHOOL_COPY"] / "school_plain.py"
sp = importlib.util.spec_from_file_location("aquarium.service.tests.school_plain", d); m = importlib.util.module_from_spec(sp); sys.modules[sp.name] = m; sp.loader.exec_module(m); T.school_plain = m
