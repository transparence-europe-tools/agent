"""Adaptateur expérimental, hors CLI. Pas de transport HTTP fourni ni installé."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re

if __package__:
    from . import garde
    from .check_md import controler_texte
else:
    import garde
    from check_md import controler_texte

AUTO_DEPOSIT = False


def deposer(dossier, texte, reservation, registre, transport, *, maintenant=None):
    """Uniquement avec une doublure de test. Jamais de relance, même après un timeout."""
    if not AUTO_DEPOSIT:
        raise ValueError("Dépôt désactivé. Remettre le fichier au bénévole.")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,80}", dossier) or reservation.get("dossier") != dossier:
        raise ValueError("Dossier de réservation différent.")
    garde.trajet(reservation["url"])
    if not reservation.get("session"):
        raise ValueError("Réservation sans session navigateur.")
    erreurs, _ = controler_texte(Path(f"TE-{dossier}.md"), texte, dossier)
    if erreurs:
        raise ValueError("Rapport invalide.")
    now = maintenant or datetime.now(timezone.utc)
    garde.reservation(reservation["debut"], now, reservation.get("expires"))
    empreinte = hashlib.sha256(texte.encode()).hexdigest()
    # La création exclusive précède l'unique tentative. Une erreur reste indéterminée.
    trace = registre / (dossier + ".tentative")
    try:
        with trace.open("x", encoding="utf-8") as f:
            json.dump({"dossier": dossier, "empreinte": empreinte, "etat": "indéterminé"}, f)
    except FileExistsError as exc:
        raise ValueError("Tentative déjà enregistrée. Vérification manuelle requise.") from exc
    ref = transport.deposer(dossier, texte, reservation["session"])
    if not isinstance(ref, str) or not re.fullmatch("[A-Za-z0-9_-]{1,64}", ref):
        raise ValueError("Référence inconnue. Ne pas renvoyer.")
    recu = transport.relire(dossier, ref)
    garde.trajet(recu["url"])
    if (recu.get("dossier"), recu.get("reference"), recu.get("etat"), recu.get("texte")) != (
            dossier, ref, "enregistré", texte):
        raise ValueError("Enregistrement non confirmé. Ne pas renvoyer.")
    with (registre / (dossier + ".confirmation")).open("x", encoding="utf-8") as f:
        json.dump({"dossier": dossier, "reference": ref, "empreinte": empreinte}, f)
    return ref
