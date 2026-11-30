import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "packages" / "engine"))
sys.path.insert(0, str(ROOT_DIR))

# Ensure required env defaults for cloud serverless execution
os.environ.setdefault("APP_MODE", "demo")
os.environ.setdefault("DEMO_MODE", "true")

from apps.api.main import app
