"""Configuración común de pytest: añade openfoam/ y scripts/ al sys.path."""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "openfoam"))
sys.path.insert(0, str(RAIZ / "scripts"))
