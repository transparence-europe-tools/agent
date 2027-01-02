"""Instantanés locaux des dossiers. Aucun effet sur les décisions de dépôt."""
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from .check_md import texte_pour_noms
    from .privacy import nom_url, possible_name
else:
    from check_md import texte_pour_noms
    from privacy import nom_url, possible_name


def _verifier(ok):
    if not ok:
        raise ValueError("Historique incomplet, modifié ou chemin non sûr. Aucune réécriture.")


def _dossier(p):
    _verifier(not p.is_symlink() and not getattr(p, "is_junction", lambda: False)())
    _verifier(not p.exists() or p.is_dir())
    return p


def _racine(data, pid):
    _verifier(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,79}", pid))
    _verifier(pid.lower() not in ("preuves", "versions", "simulation"))
    return _dossier(_dossier(_dossier(data) / "versions") / pid)


def _lire(p):
    _verifier(not p.is_symlink() and p.is_file())
    return p.read_bytes()


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _contenu(dossier, base):
    for p in dossier.iterdir():
        if p.name == ".DS_Store" and not p.is_symlink() and p.is_file():
            continue
        if p.is_dir():
            yield from _contenu(_dossier(p), base)
        else:
            yield p.relative_to(base).as_posix(), _lire(p)


def capturer(data, pid, *, ouvrage=False, empreinte=None, reconstruire=None):
    """Seuls le calcul et les productions du moteur entrent dans une nouvelle version."""
    _racine(data, pid)
    dossier = _dossier(data / pid)
    calcul = "calcul.json" if ouvrage else pid + ".json"
    brut = _lire(dossier / calcul)
    _verifier(empreinte is None or _sha(brut) == empreinte)
    _verifier(not ouvrage or not (dossier / (pid + ".json")).exists())
    noms = [calcul, f"TE-{pid}.md", "lecture.md"]
    for nom in noms:
        _verifier(not (dossier / nom).is_symlink())
    liste = historique(data, pid)
    if liste:
        # La toute première référence est déjà archivée. Ne jamais reprendre
        # une version de travail annotée, même si plusieurs copies anciennes existent.
        racine, fiche, _ = liste[0]
        _verifier(fiche["origine"] == "référence" and
                  fiche["fichiers"].get(f"{pid}/{calcul}") == _sha(brut))
        attendus = [f"{pid}/{nom}" for nom in noms] + [f"preuves/{pid}.{e}" for e in ("md", "json")]
        return {nom: _lire(racine / nom) for nom in attendus if nom in fiche["fichiers"]}
    if empreinte is not None:
        # Ancienne installation sans archive. Rééditer depuis le relevé du
        # journal plutôt que copier du texte libre non authentifié.
        _verifier(not ouvrage and reconstruire is not None)
        return reconstruire(brut)
    fichiers = {f"{pid}/{nom}": _lire(dossier / nom)
                for nom in noms if (dossier / nom).is_file()}
    for nom, corps in fichiers.items():
        if nom.endswith(".md"):
            texte = corps.decode("utf-8")
            _verifier(not re.search(r"(?i)@|(?:annotation|note) (?:privée|personnelle)", texte))
            lignes = []
            for ligne in texte.splitlines():
                url = re.fullmatch(r"\[[123]\] (https://\S+)", ligne)
                if url:
                    _verifier(not nom_url(url[1]))
                else:
                    lignes.append(ligne)
            _verifier(not possible_name(texte_pour_noms(lignes)))
    _verifier(f"{pid}/TE-{pid}.md" in fichiers)
    if ouvrage:
        _verifier(f"{pid}/calcul.json" in fichiers and f"{pid}/lecture.md" in fichiers)
        _verifier(f"{pid}/{pid}.json" not in fichiers)
        calc = fichiers[f"{pid}/calcul.json"]
        _verifier(empreinte is None or _sha(calc) == empreinte)
        if "attestation" in json.loads(calc):
            for ext in ("md", "json"):
                nom = f"preuves/{pid}.{ext}"
                fichiers[nom] = _lire(_dossier(data / "preuves") / (pid + "." + ext))
            _verifier(json.loads(fichiers[f"preuves/{pid}.json"])["releve_sha256"] == _sha(calc))
    else:
        brut = fichiers.get(f"{pid}/{pid}.json")
        _verifier(brut and (empreinte is None or _sha(brut) == empreinte))
        obj = json.loads(brut)
        _verifier(obj["id"] == pid and obj["simulation"] is False)
        if not obj["version_kit"].startswith(("0.2.", "0.3.")):
            _verifier(f"{pid}/lecture.md" in fichiers)
        for ext in ("md", "json"):
            nom = f"preuves/{pid}.{ext}"
            fichiers[nom] = _lire(_dossier(data / "preuves") / (pid + "." + ext))
        preuve = json.loads(fichiers[f"preuves/{pid}.json"])
        _verifier(preuve["id"] == pid and preuve["releve_sha256"] == _sha(brut))
    return fichiers


def historique(data, pid):
    racine = _racine(data, pid)
    if not racine.exists():
        return []
    resultat = []
    precedent = None
    dossiers = (p for p in racine.iterdir()
                if not (p.name == ".DS_Store" and not p.is_symlink() and p.is_file()))
    for numero, p in enumerate(sorted(dossiers), 1):
        _verifier(p.name == f"v{numero:06d}")
        brut = _lire(_dossier(p) / "version.json")
        fiche = json.loads(brut)
        _verifier(fiche["id"] == pid and fiche["numero"] == numero and fiche["precedent"] == precedent)
        empreintes = {k: _sha(v) for k, v in _contenu(p, p) if k != "version.json"}
        _verifier(fiche["fichiers"] == empreintes and f"{pid}/TE-{pid}.md" in empreintes)
        precedent = _sha(brut)
        resultat.append((p, fiche, precedent))
    return resultat


def ajouter(data, pid, fichiers, origine):
    """Le dossier complet apparaît par renommage. Ne jamais recycler un numéro."""
    racine = _racine(data, pid)
    liste = historique(data, pid)
    empreintes = {nom: _sha(b) for nom, b in fichiers.items()}
    if origine == "référence":
        for p, fiche, _ in liste:
            if fiche["origine"] == origine:
                if all(fiche["fichiers"].get(k) == v for k, v in empreintes.items()):
                    return p
                break
    numero = len(liste) + 1
    _verifier(numero <= 999999)
    nom = f"v{numero:06d}"
    fiche = dict(id=pid, numero=numero, origine=origine, date_utc=datetime.now(timezone.utc).isoformat(),
                 precedent=liste[-1][2] if liste else None, fichiers=empreintes)
    racine.parent.mkdir(mode=0o700, exist_ok=True)
    racine.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=racine.parent, prefix=".preparation-") as travail:
        tmp = Path(travail) / nom
        tmp.mkdir(mode=0o700)
        for rel, contenu in fichiers.items():
            chemin = tmp / rel
            _verifier(chemin.is_relative_to(tmp) and ".." not in Path(rel).parts)
            chemin.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            with chemin.open("xb") as f:
                f.write(contenu)
        (tmp / "version.json").write_text(json.dumps(fiche, ensure_ascii=False, indent=2) + "\n",
                                           encoding="utf-8")
        dest = racine / nom
        _verifier(not dest.exists() and not dest.is_symlink())
        os.rename(tmp, dest)
    return dest


def choisir(data, pid, numero):
    liste = historique(data, pid)
    if not 1 <= numero <= len(liste):
        raise ValueError("Numéro de version absent.")
    return liste[numero - 1][0]
