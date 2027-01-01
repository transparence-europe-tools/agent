"""Installation et bilan local du profil dédié. Aucune connexion ni copie d'identifiants."""
from pathlib import Path

from .install import NAME, install


def base_for(home):
    home = Path(home)
    root = home.parent.parent if home.parent.name == "profiles" else home
    if not root.is_absolute() or root.name != ".hermes" or not root.is_dir():
        raise ValueError("Utilisez la racine standard de l’application Hermès.")
    return root


def removed(base):
    marker = base / "profiles" / ".deleted" / NAME
    return marker.exists() or marker.is_symlink()


def prepare(home, state, preferences):
    base = base_for(home)
    dest = base / "profiles" / NAME
    if removed(base):
        return
    if dest.exists() or dest.is_symlink():
        # Relancer Hermès ou installer le plugin sur un second profil ne remplace rien.
        install(base, check_only=True)
        if not state.get("created"):
            return
    else:
        if state.get("created"):
            return  # Respecter la suppression ou le déplacement du profil.
        from .agent.te import demo
        install(base, probe=lambda folder: demo(folder, quiet=True))
        state.set("created", True)
    sync_preferences(dest, state, preferences)


def sync_preferences(dest, state, preferences):
    """Seul le plugin créateur gère les champs saisis dans ses réglages."""
    from .agent.te import DEFAULT, dump, load, validate

    data = dest / "te-data"
    path = data / "settings.json"
    if (not data.is_dir() or data.is_symlink() or path.is_symlink()
            or getattr(data, "is_junction", lambda: False)()):
        raise ValueError("Dossier de préférences incorrect.")
    current = load(path) if path.exists() else dict(DEFAULT)
    updated = dict(current)
    managed = set(state.get("managed_fields", []))
    for key, field in (("pseudo", "pseudo"), ("email", "email_bilan")):
        value = preferences.get(field, "")
        if not isinstance(value, str):
            raise ValueError("Préférence invalide.")
        value = value.strip()
        if value or key in managed:
            updated[key] = value
            managed.add(key)
    validate(updated)
    if updated != current:
        dump(path, updated)
    if sorted(managed) != state.get("managed_fields", []):
        state.set("managed_fields", sorted(managed))


def status_text(home):
    base = base_for(home)
    dest = base / "profiles" / NAME
    if removed(base) or not dest.is_dir():
        return "Profil te-citoyen absent ou supprimé. Aucune recréation automatique."
    try:
        install(base, check_only=True)
    except (OSError, ValueError, KeyError, TypeError):
        return "Le profil te-citoyen existe déjà et diffère du kit. Aucun fichier remplacé."
    return ("Le profil te-citoyen est installé. Sélectionnez-le dans Hermès, "
            "choisissez votre modèle et demandez la démonstration locale.")
