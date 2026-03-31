import sys
from pathlib import Path

def resource_path(relative: str | Path) -> Path:
    """
    Retourne un chemin vers un fichier embarqué par PyInstaller.
    En mode normal : chemin réel
    En mode exécutable --onefile : chemin dans le bundle (_MEIPASS)
    """
    base_path = getattr(sys, "_MEIPASS", Path.cwd())
    return Path(base_path) / relative