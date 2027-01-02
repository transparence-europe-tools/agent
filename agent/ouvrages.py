"""Pièces locales des infrastructures. Les valeurs annoncées ne valent jamais preuve."""
import hashlib
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

if __package__:
    from . import rapports
    from .check_md import controler_texte
    from .vigilance import lire_json
else:
    import rapports
    from check_md import controler_texte
    from vigilance import lire_json


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoder(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def attester(path, pieces):
    """Ne conserver ni chemin privé ni copie du texte intégral de la source."""
    sources = pieces.get("sources") if isinstance(pieces, dict) else None
    if not isinstance(sources, list) or not sources or not isinstance(sources[0], dict):
        raise ValueError("Source primaire absente ou de type inattendu.")
    primaire = sources[0]
    if not isinstance(primaire.get("url"), str) or not primaire["url"].strip():
        raise ValueError("Adresse de la source primaire absente ou invalide.")
    if not isinstance(pieces.get("repere"), str) or not pieces["repere"].strip():
        raise ValueError("Un repère non vide est requis pour la source primaire.")
    nom = primaire.get("extrait")
    etat = dict(initial=False, final=False, sha256=None)
    if not nom:
        return etat
    if not isinstance(nom, str) or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*\.txt", nom):
        raise ValueError("Extrait UTF-8 à placer à côté du relevé.")
    fichier = path.parent / nom
    if fichier.is_symlink():
        raise ValueError("Lien d’extrait refusé.")
    if not fichier.is_file() or fichier.stat().st_size > 2_000_000:
        return etat
    raw = fichier.read_bytes()
    etat["sha256"] = sha(raw)
    lignes = raw.decode("utf-8-sig").splitlines()
    # Une URL et un repère distincts préviennent un rapprochement avec une autre page.
    if lignes[:2] != [primaire["url"], pieces["repere"]]:
        return etat
    for cle, label in (("initial", "Estimation initiale"), ("final", "Estimation finale")):
        mentions = [s for s in lignes[2:] if s.casefold().startswith(label.casefold())]
        if len(mentions) != 1:
            continue
        m = re.fullmatch(label + r"\s*:\s*([0-9]+(?:[ \u00a0\u202f][0-9]{3})*(?:[.,][0-9]{1,2})?)"
                         r"\s*(€|EUR|millions? d[’']euros|M€)", mentions[0], re.I)
        if m and len(m[1]) <= 28:
            facteur = 100 if m[2].upper() in ("€", "EUR") else 100_000_000
            etat[cle] = Decimal("".join(m[1].split()).replace(",", ".")) * facteur == pieces[cle]
    return etat


def preuve(obj, empreinte):
    doc = dict(id=obj["id"], releve_sha256=empreinte, kit=obj["version_kit"],
               extraction_utc=obj["extraction_utc"], source=obj["source"], montants=obj["attestation"],
               verdict="Bloqué" if obj["limites"] else "Relecture", limites=obj["limites"])
    texte = [f"# Infrastructure · {obj['id']}", doc["verdict"], obj["source"]["url"],
             "Consultation " + obj["source"]["date"], "Extraction " + obj["extraction_utc"],
             "Relevé SHA-256 " + empreinte, "Extrait SHA-256 " + (obj["attestation"]["sha256"] or "inconnu")]
    for cle in ("initial", "final"):
        statut = "retrouvé" if obj["attestation"][cle] else "non vérifié"
        texte.append(f"Montant {cle} en centimes · {obj['calcul'][cle]} · {statut}")
    return encoder(doc), ("\n".join(texte + obj["limites"]) + "\n").encode()


def preparer(dossier, path, initial, version, eur):
    pieces = rapports.lire_objet(path)
    attestation = attester(path, pieces)
    texte, bilan = rapports.infrastructure(dossier, pieces, initial, eur, attestation=attestation)
    pid = dossier["id"]
    md = f"TE-{pid}.md"
    erreurs, _ = controler_texte(Path(md), texte, pid, imposees=dossier["sources"])
    if erreurs:
        raise ValueError(" • ".join(erreurs))
    lecture = rapports.reordonner(texte, rapports.LECTURE).encode()
    source = {k: pieces["sources"][0][k] for k in ("url", "date", "nature", "version")}
    bilan.update(id=pid, version_kit=version, source=source, attestation=attestation,
                 extraction_utc=datetime.now(timezone.utc).isoformat(),
                 markdown_sha256=sha(texte.encode()), lecture_sha256=sha(lecture))
    brut = encoder(bilan)
    doc, fiche = preuve(bilan, sha(brut))
    return bilan, {f"{pid}/{md}": texte.encode(), f"{pid}/lecture.md": lecture,
                   f"{pid}/calcul.json": brut, f"preuves/{pid}.json": doc, f"preuves/{pid}.md": fiche}


def controler(root, pid, empreinte=None):
    dossier = root / pid
    md = dossier / f"TE-{pid}.md"
    calcul = dossier / "calcul.json"
    lecture = dossier / "lecture.md"
    preuve_json, preuve_md = (root / "preuves" / (pid + ext) for ext in (".json", ".md"))
    if any(p.is_symlink() for p in (dossier, md, calcul, lecture, root / "preuves", preuve_json, preuve_md)):
        raise ValueError("Lien de preuve refusé.")
    brut = calcul.read_bytes()
    obj = lire_json(brut)
    if obj["id"] != pid or (empreinte is not None and sha(brut) != empreinte):
        raise ValueError("Calcul modifié ou identifiant différent.")
    if preuve(obj, sha(brut)) != (preuve_json.read_bytes(), preuve_md.read_bytes()):
        raise ValueError("Fiche de preuve modifiée.")
    if rapports.variation(obj["calcul"]["initial"], obj["calcul"]["final"]) != obj["calcul"]:
        raise ValueError("Variation incohérente.")
    for chemin, cle in ((md, "markdown_sha256"), (lecture, "lecture_sha256")):
        corps = chemin.read_bytes()
        erreurs, _ = controler_texte(md, corps.decode(), pid, lecture=chemin == lecture)
        if erreurs or sha(corps) != obj[cle]:
            raise ValueError("Rapport modifié ou invalide. Refaire le calcul depuis les pièces.")
    if obj["limites"] or not all(obj["attestation"][k] for k in ("initial", "final")):
        raise ValueError("Dossier bloqué • " + " • ".join(obj["limites"]))
    return md.read_text(encoding="utf-8")
