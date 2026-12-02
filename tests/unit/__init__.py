import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

# The unit tests check the English source texts; the German catalog has its own test.
os.environ["LANGUAGE"] = "C"
os.environ["LC_ALL"] = "C"
