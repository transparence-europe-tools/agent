"""Installation locale, sans téléchargement, sans import d'Hermès ni de clés."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "VERSION").read_text().strip()
NAME = "te-citoyen"
SKILL = "skills/transparence-europe"
STAMP = ".te-install.json"


def fail_if(flag, message):
    if flag:
        raise ValueError(message)


def hashes(folder):
    result = {}
    for item in sorted(folder.rglob("*")):
        fail_if(item.is_symlink() or getattr(item, "is_junction", lambda: False)(), "Lien dans le code géré : " + item.name)
        if item.is_file() and "__pycache__" not in item.parts and item.name != ".DS_Store":
            result[item.relative_to(folder).as_posix()] = hashlib.sha256(item.read_bytes()).hexdigest()
    return result


def snapshot(profile):
    skill = profile / SKILL
    fail_if(not skill.is_dir(), "Compétence manquante")
    return {"skill": hashes(skill), "soul": hashlib.sha256((profile / "SOUL.md").read_bytes()).hexdigest()}


def safe(profile):
    for name in ("skills", SKILL, "SOUL.md", STAMP, "browser", "config.yaml", "te-data"):
        path = profile / name
        fail_if(path.is_symlink() or getattr(path, "is_junction", lambda: False)(), "Lien refusé : " + name)


def check(profile):
    safe(profile)
    fail_if(not (profile / STAMP).is_file(), "Profil non géré. Aucun fichier remplacé.")
    info = json.loads((profile / STAMP).read_text(encoding="utf-8"))
    fail_if(info.get("name") != NAME or info.get("files") != snapshot(profile),
            "Code ou SOUL.md modifié localement. Sauvegardez les changements avant de continuer.")
    fail_if(not (profile / "config.yaml").is_file(), "Configuration Hermès absente.")
    return info


def populate(stage, profile):
    target = stage / SKILL
    expected = hashes(ROOT / "agent")
    shutil.copytree(ROOT / "agent", target, symlinks=True, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
    fail_if(hashes(target) != expected, "Copie incomplète")
    soul = (ROOT / "SOUL.md").read_text(encoding="utf-8")
    (stage / "SOUL.md").write_text(soul.replace("{{SKILL}}", str(profile / SKILL)), encoding="utf-8")
    info = {"version": VERSION, "name": NAME, "files": snapshot(stage)}
    (stage / STAMP).write_text(json.dumps(info, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--home", type=Path, default=Path.home(), help="Dossier utilisateur, pour installation isolée")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--update", action="store_true")
    actions.add_argument("--check", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    home = args.home.expanduser().resolve(strict=True)
    install(home / ".hermes", check_only=args.check, update=args.update)


def install(base, *, check_only=False, update=False, probe=None, migrate_from=None):
    """Point commun au plugin Desktop et à l'outil de maintenance."""
    fail_if(sys.version_info < (3, 11), "Python 3.11 minimum")
    fail_if(not base.is_absolute(), "Racine Hermès non absolue")
    home = base.parent
    profiles = base / "profiles"
    dest = profiles / NAME
    fail_if(any(c in str(home) for c in ("\r", "\n")), "Chemin non pris en charge")
    for path in (base, profiles, dest):
        fail_if(path.is_symlink() or getattr(path, "is_junction", lambda: False)(), "Lien non pris en charge : " + str(path))
    if migrate_from is not None:
        fail_if(check_only or update or probe is None, "Migration incorrecte")
        update = check(dest).get("version") == migrate_from
        check_only = not update
    if check_only:
        fail_if(not dest.is_dir(), "Profil absent")
        info = check(dest)
        source = (ROOT / "SOUL.md").read_text(encoding="utf-8").replace("{{SKILL}}", str(dest / SKILL))
        fail_if(info["version"] != VERSION or hashes(ROOT / "agent") != info["files"]["skill"]
                or (dest / "SOUL.md").read_text(encoding="utf-8") != source,
                "Version locale différente. Vérifiez la mise à jour.")
        if __name__ == "__main__":
            print("OK • profil", NAME, info["version"], "• code intact • modèle et navigation non testés")
        return
    if update:
        check(dest)
        fail_if(any((dest / n).exists() for n in ("gateway.lock", "gateway.pid")),
                "Passerelle détectée. Fermez ce profil proprement avant la mise à jour.")
    else:
        fail_if(dest.exists(), "Profil existant. Aucun écrasement. Pour ce kit, utilisez --update.")
        for folder in (base, profiles):
            folder.mkdir(mode=0o700, exist_ok=True)
    for folder in (base, profiles, dest):
        if os.name == "posix" and folder.exists():
            fail_if(folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o022,
                    "Dossier non privé ou autre propriétaire : " + str(folder))
    with tempfile.TemporaryDirectory(dir=profiles, prefix=".te-stage-") as td:
        stage = Path(td) / NAME
        populate(stage, dest)
        if not update:
            (stage / "browser").mkdir()
            (stage / "te-data").mkdir()
            config = {"browser": {"cloud_provider": "local", "headed": True,
                                  "user_data_dir": str(dest / "browser"), "use_real_profile": False},
                      "approvals": {"mode": "manual"}, "platforms": {"discord": {"enabled": False}},
                      "platform_toolsets": {"cli": ["browser", "terminal", "file", "skills"]}}
            (stage / "config.yaml").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
            # Le profil est préparé hors de sa destination. Seul le renommage le publie.
            stage.chmod(0o700)
            (stage / "config.yaml").chmod(0o600)
            if probe is not None:
                probe(stage / "te-data" / "simulation")
                check(stage)
            fail_if(dest.exists() or dest.is_symlink(), "Profil apparu pendant l’installation")
            stage.rename(dest)
        else:
            if probe is not None:
                probe(stage / "te-data" / "simulation")
            backup = Path(tempfile.mkdtemp(prefix=".te-backup-", dir=profiles))
            (backup / "skills").mkdir()
            moved = []
            try:
                for name in (SKILL, "SOUL.md", STAMP):
                    (dest / name).rename(backup / name)
                    moved.append(name)
                    (stage / name).rename(dest / name)
                check(dest)
            except BaseException:
                for name in reversed(moved):
                    if (dest / name).exists():
                        (dest / name).rename(stage / name)
                    (backup / name).rename(dest / name)
                raise
            if probe is None:
                print("Ancien code conservé dans", backup)
    if probe is not None:
        return update
    print("Profil prêt", dest, "•", VERSION)
    print("Choix du modèle : hermes -p te-citoyen model")
    print("Démarrage : hermes -p te-citoyen")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit("Installation interrompue • " + str(exc))
