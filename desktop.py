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


def probe(folder):
    """Exécuter les contrôles et la simulation dans un dossier temporaire."""
    from .agent import preflight, te
    preflight.run()
    te.demo(folder, quiet=True)


def prepare(home, state, preferences):
    base = base_for(home)
    dest = base / "profiles" / NAME
    if removed(base):
        return
    if dest.exists() or dest.is_symlink():
        # Migration limitée aux versions précédentes créées par ce plugin.
        # Les préférences et les dossiers de travail ne font pas partie de la migration.
        if not state.get("created"):
            install(base, check_only=True)
            return
        versions = ("0.2.0", "0.3.0-rc1", "0.3.0-rc2", "0.4.0-rc1", "0.4.0-rc2", "0.5.0-rc1", "0.6.0-rc1")
        if install(base, migrate_from=versions, probe=probe):
            return
    else:
        if state.get("created"):
            return  # Respecter la suppression ou le déplacement du profil.
        install(base, probe=probe)
        state.set("created", True)
    sync_preferences(dest, state, preferences)


def local_settings(dest):
    from .agent.te import DEFAULT, SITE, load

    data = dest / "te-data"
    path = data / "settings.json"
    if (not data.is_dir() or data.is_symlink() or path.is_symlink()
            or getattr(data, "is_junction", lambda: False)()):
        raise ValueError("Dossier de préférences incorrect.")
    current = load(path) if path.exists() else dict(DEFAULT)
    # Les anciennes autorisations ne sont ni appliquées ni réécrites.
    incompatible = (current.get("automatic", False) is not False
                    or current.get("url", "") not in ("", SITE))
    return path, current, incompatible


def sync_preferences(dest, state, preferences):
    """Seul le plugin créateur gère les champs saisis dans ses réglages."""
    from .agent.te import DEFAULT, dump, validate

    path, current, incompatible = local_settings(dest)
    if incompatible:
        return
    updated = dict(current)
    managed = set(state.get("managed_fields", []))
    for key, field in (("pseudo", "pseudo"), ("email", "email_bilan")):
        value = preferences.get(field)
        if value is None:
            continue
        if not isinstance(value, str):
            raise ValueError("Préférence invalide.")
        value = value.strip()
        if value or key in managed:
            updated[key] = value
            managed.add(key)
    # Une préférence vide n'annule pas un choix antérieur du propriétaire.
    accord = preferences.get("cordis_sparql")
    if accord is not None:
        if not isinstance(accord, str) or accord.strip().casefold() not in ("", "oui", "non"):
            raise ValueError("Pour CORDIS, indiquez oui ou non ou laissez le champ vide.")
        if accord.strip():
            updated["sparql_enabled"] = accord.strip().casefold() == "oui"
    validate({**DEFAULT, **updated})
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
    try:
        _, current, incompatible = local_settings(dest)
    except (OSError, ValueError, TypeError, AttributeError):
        return "Réglages illisibles. Ne lancez pas de mission avant vérification."
    if incompatible:
        return ("Mission bloquée. L’ancienne adresse ou l’autorisation de dépôt automatique "
                "est incompatible avec cette version. Vos réglages sont conservés. "
                "Consultez la rubrique « Mettre à jour » du guide avant de reprendre.")
    accord = "autorisé sur demande" if current.get("sparql_enabled") is True else "désactivé"
    return ("Le profil te-citoyen est installé. Sélectionnez-le dans Hermès, "
            "choisissez votre modèle et demandez la démonstration locale. "
            f"Contrôle CORDIS par SPARQL {accord}.")
