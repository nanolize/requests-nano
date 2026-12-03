import sys

if sys.version_info < (3, 10):
    sys.exit("Requests requires Python 3.10 or later.")

from setuptools import setup

setup()
