"""Lance uniquement la version installée du kit dans le profil te-citoyen."""
from pathlib import Path
import subprocess
import sys

if __name__ == "__main__":
    profile = Path.home() / ".hermes" / "profiles" / "te-citoyen"
    cli = profile / "skills" / "transparence-europe" / "te.py"
    if not cli.is_file() or not (profile / ".te-install.json").is_file():
        sys.exit("Profil absent. Lancez python3 install.py dans le dossier téléchargé.")
    sys.exit(subprocess.call([sys.executable, "-B", str(cli), *sys.argv[1:]]))
