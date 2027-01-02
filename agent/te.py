"""Vérification locale Horizon Europe. Comparaison SPARQL facultative, aucun dépôt."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
import zipfile
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from email.message import EmailMessage
from pathlib import Path

from contextlib import redirect_stdout

if __package__:
    from . import garde
    from . import ouvrages
    from . import versions
    from . import mission
    from . import rapports
    from . import preuves
    from . import mesures
    from .check_md import controler, controler_texte
    from .vigilance import HORIZON, empreinte, lire_json, ratio, require_python, verifier_cordis
else:
    import garde
    import ouvrages
    import versions
    import mission
    import rapports
    import preuves
    import mesures
    from check_md import controler, controler_texte
    from vigilance import HORIZON, empreinte, lire_json, ratio, require_python, verifier_cordis

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "te-data"
CORDIS = "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip"
FTS = "https://ec.europa.eu/budget/financial-transparency-system/download/{}_FTS_dataset_en.csv"
SITE = garde.SITE
FIELDS = ("Commitment contracted amount (EUR) (A)", "Additional/Reduced amount (EUR) (B)",
          "Commitment total amount (EUR) (A+B)", "Commitment consumed amount (EUR)")
LABELS = ("initial", "variation", "revise", "consomme")
DEFAULT = {"pseudo": "", "email": "", "url": SITE, "mode": "local", "automatic": False}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def source_etat(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def source_stable(path, avant):
    require(avant == source_etat(path), "Export modifié pendant la lecture.")


def digest(path):
    require_python()
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic(path, body):
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(body if isinstance(body, bytes) else body.encode("utf-8"))
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def dump(path, obj):
    atomic(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def load(path):
    return lire_json(path.read_bytes())


def identifier(value):
    require(re.fullmatch(r"[0-9]{5,12}", value), "Identifiant Horizon Europe numérique attendu.")
    return value


def amount(raw, fts=False):
    s = raw.strip().replace("\u00a0", "").replace(" ", "")
    if not s or s.lower() in ("n/a", "null", "n/a-notapplicable", "-", "*****"):
        return None
    if fts and "," in s:
        require(re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s), "Montant FTS anglais ambigu.")
        s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    require(len(s) < 24 and re.fullmatch(r"-?\d+(\.\d+)?", s), "Montant non reconnu.")
    v = Decimal(s) * 100
    require(v == v.to_integral_value(), "Fraction de centime. Analyse manuelle nécessaire.")
    return int(v)


def eur(n):
    if n is None:
        return "Indéterminé"
    whole, cents = divmod(abs(n), 100)
    unit = f"{whole:,}".replace(",", " ")
    return ("−" if n < 0 else "") + f"{unit},{cents:02d} €"


def rows(stream, sep, needed, match=None, *, bornes=False):
    # Les textes libres des exports Horizon peuvent contenir des guillemets
    # non échappés. Ne jamais réparer silencieusement la ligne ciblée.
    reader = csv.reader(stream, delimiter=sep, strict=match is None)
    cols = [" ".join(c.split()) for c in next(reader, [])]
    require(len(cols) == len(set(cols)) and set(needed) <= set(cols), "Colonnes absentes ou dupliquées. Vérifier le format de l'export.")
    if match is not None:
        index = cols.index(needed[0])
    end = reader.line_num
    for row in reader:
        start, end = end + 1, reader.line_num
        if not row:
            continue
        if match is not None and len(row) > index and row[index].strip() != match:
            continue
        require(len(row) == len(cols), "Colonnes incohérentes, ligne " + str(reader.line_num))
        yield ((start, end) if bornes else end), dict(zip(cols, row))


def from_zip(archive, filename, needed, pid, *, regles=HORIZON, bom=None):
    hits = [n for n in archive.namelist() if n.split("/")[-1].lower() == filename]
    require(len(hits) == 1, filename + " absent ou ambigu.")
    member = hits[0]
    require(not member.startswith("/") and ".." not in member.split("/") and "\\" not in member,
            "Chemin CSV non autorisé dans l’archive.")
    require(archive.getinfo(hits[0]).file_size <= 4_000_000_000, "Fichier décompressé trop grand.")
    with archive.open(member) as src:
        if bom is not None and src.peek(3).startswith(b"\xef\xbb\xbf"):
            bom.append(filename)
        with io.TextIOWrapper(src, encoding=regles.encodage, newline="") as stream:
            yield from rows(stream, ";", needed, pid, bornes=True)


def cordis(pid, path, limits, *, regles=HORIZON, observer=None, convention=None):
    regles.valider()
    bom = []
    with zipfile.ZipFile(path) as z:
        projects = [(n, r) for n, r in from_zip(z, "project.csv", ("id", "ecMaxContribution", "totalCost"), pid, regles=regles, bom=bom)
                    if r["id"].strip() == pid]
        mini, maxi = regles.cardinalite
        require(mini <= len(projects) <= maxi and len(projects) == 1,
                f"Convention absente ou ambiguë dans project.csv. Bornes {mini} à {maxi}.")
        (first, line), p = projects[0]
        if convention is not None:
            # Utilisation en mémoire seulement, sans conserver ni imprimer le texte libre.
            convention.extend([p.get("acronym", "").strip(), p.get("title", "").strip()])
        ceiling = regles.montant(p["ecMaxContribution"], amount)
        cost = regles.montant(p["totalCost"], amount)
        people = []
        unique = set()
        coordinators = []
        for (debut, n), r in from_zip(z, "organization.csv", regles.partenaires, pid, regles=regles, bom=bom):
            if r["projectID"].strip() != pid:
                continue
            key = r.get("organisationID") or r.get("organizationID") or r.get("id")
            key = (key or "").strip()
            if not key or key in unique:
                limits.add("Identifiant d'organisme manquant ou répété")
            unique.add(key)
            people.append({"ligne_debut": debut, "ligne": n,
                           "cle": regles.prefixe + (empreinte(key) or "inconnue"),
                           "libelle_sha256": empreinte(r.get("name") or r.get("shortName") or ""),
                           "net": regles.montant(r["netEcContribution"], amount)})
            if observer is not None:
                observer(r, people[-1])
            if r.get("role", "").strip().lower() == "coordinator":
                coordinators.append(r.get("country", "").strip())
            if any(r.get(k, "").strip().lower() in ("true", "1", "yes") for k in ("endOfParticipation", "terminated")):
                limits.add("Participation terminée à examiner")
    net = sum(i["net"] for i in people) if people and all(i["net"] is not None for i in people) else None
    if ceiling is None or cost is None or net is None:
        limits.add("Données CORDIS incomplètes")
    gap = None if "ecart" not in regles.calculs or ceiling is None or net is None else ceiling - net
    if gap:
        limits.add("Écart interne CORDIS à expliquer")
    status = p.get("status", "").strip().upper()
    if status not in ("SIGNED", "CLOSED", "TERMINATED"):
        status = "Indéterminé"
    if status in ("TERMINATED", "Indéterminé"):
        limits.add("Statut à vérifier")
    dates = []
    for name in ("startDate", "endDate"):
        try:
            dates.append(date.fromisoformat(p.get(name, "")[:10]).isoformat())
        except ValueError:
            limits.add("Période inconnue")
            dates.append("Indéterminé")
    if dates[0] > dates[1]:
        limits.add("Période incohérente")
    if len(coordinators) > 1:
        limits.add("Plusieurs coordinateurs à vérifier")
    country = (coordinators[0] if len(coordinators) == 1 else
               p.get("coordinatorCountries") or p.get("coordinatorCountry") or "")
    return dict(plafond=ceiling, cout=cost, net=net, ecart=gap, ligne_debut=first, ligne=line, organismes=people,
                titre_sha256=empreinte(p.get("title", "")), fichiers_bom=bom,
                ratio_centiemes=ratio(ceiling, cost) if cost and ceiling is not None else None,
                part_unique=len(people) == 1, revision=regles.revision, question=regles.question,
                statut=status, debut=dates[0], fin=dates[1],
                pays=country if re.fullmatch("[A-Z]{2}", country) else "À vérifier")


def read_fts(pid, pairs, limits, *, convention=None):
    if __package__:
        from .pistes_fts import Pistes
    else:
        from pistes_fts import Pistes
    pistes = Pistes(identifier(pid), convention)
    sources, refs, years, per_year = [], {}, set(), {}
    arrondis, conflits = {}, set()
    for spec in pairs:
        year, sep, filename = spec.partition("=")
        require(sep and re.fullmatch("20[0-9]{2}", year) and year not in years, "FTS attendu une fois par année sous la forme 2025=fichier.csv.")
        years.add(year)
        path = Path(filename)
        avant = source_etat(path)
        sources.append({"url": FTS.format(year), "sha256": digest(path), "annee": year})
        annual = {}
        with path.open(encoding="utf-8-sig", newline="") as file:
            for line, row in rows(file, ",", ("Project ID", "Reference (Budget)", *FIELDS)):
                require(row.get("Year", "").strip() in ("", year), "Millésime FTS incohérent.")
                key = row["Project ID"].strip()
                if key != pid:
                    pistes.observer(year, line, row, FIELDS, amount)
                    continue
                ref = row["Reference (Budget)"].strip()
                if not re.fullmatch(r"[A-Za-z0-9._/-]{1,70}", ref) or ref.upper() in ("N/A", "NULL"):
                    limits.add("Référence budgétaire absente ou invalide")
                    pistes.limites.add("Relevé FTS exact incomplet")
                    continue
                vals = [amount(row[k], True) for k in FIELDS]
                if None in vals:
                    limits.add("Montant manquant dans le relevé FTS")
                else:
                    # En centimes signés, après addition. À mi-chemin, la règle
                    # de départage de l'éditeur est inconnue. Ne pas deviner.
                    delta = vals[2] - (vals[0] + vals[1])
                    if delta and vals[2] % 100 == 0 and abs(delta) < 50:
                        arrondis[ref] = delta
                    elif delta:
                        limits.add("Incohérence du relevé FTS hors arrondi à l’euro")
                prev = refs.setdefault(ref, {"valeurs": vals, "lignes": []})
                if prev["valeurs"] != vals:
                    conflits.add(ref)
                    limits.add("Conflit de montants pour une même référence FTS")
                prev["lignes"].append([year, line])
                annual[ref] = vals
        source_stable(path, avant)
        per_year[year] = sorted(annual)
    # La preuve cite la première ligne. Si les lignes divergent, aucun
    # résidu unique ne peut être attribué à cette référence.
    for ref in conflits:
        arrondis.pop(ref, None)
    if refs.keys() & pistes.autres:
        limits.add("Référence budgétaire partagée avec une ligne hors cible")
    if not refs:
        limits.add("Aucun rapprochement FTS exact")
    if pistes.lignes:
        limits.add("Piste textuelle FTS non confirmée")
    ambiguous = any("FTS" in l or "budgétaire" in l for l in limits)
    totals = {label: None if ambiguous else sum(v["valeurs"][i] for v in refs.values())
              for i, label in enumerate(LABELS)}
    if len([y for y in per_year.values() if y]) > 1:
        limits.add("Plusieurs millésimes FTS à rapprocher séparément")
        totals = dict.fromkeys(LABELS)
    rapport = dict(references=refs, par_annee=per_year, arrondis=arrondis, **totals)
    if pistes.lignes:
        rapport["piste"] = pistes.bilan(refs, conflits, LABELS)
    return sources, rapport


def provenance(instant):
    return dict(date_extraction_utc=instant.isoformat(), origine_authentifiee=False)


def analyse(pid, path, pairs, model, demo=False, *, collecte=False):
    identifier(pid)
    require(re.fullmatch(r"[\w./+: -]{1,60}", model) and model.strip(), "Nom de modèle invalide.")
    limits = set()
    path = Path(path)
    avant = source_etat(path)
    convention = []
    c = cordis(pid, path, limits, convention=convention)
    verifier_cordis(c)
    sha_cordis = digest(path)
    source_stable(path, avant)
    if collecte:
        require(len(pairs) <= 3, "Trois millésimes maximum dans la collecte.")
    else:
        require(len(pairs) <= 2, "Deux millésimes FTS maximum par rapport, avec la source CORDIS.")
    files, f = read_fts(pid, pairs, limits, convention=convention)
    if c["plafond"] is not None and f["revise"] is not None and c["plafond"] != f["revise"]:
        if f["revise"] - sum(f["arrondis"].values()) != c["plafond"]:
            limits.add("Engagement révisé et plafond à rapprocher")
    if f["consomme"] is not None and not 0 <= f["consomme"] <= f["revise"]:
        limits.add("Consommation à examiner")
    return dict(id=pid, format_version=1, date=date.today().isoformat(), modele=model, simulation=demo,
                unite="centime EUR", cordis=c, fts=f, limites=sorted(limits),
                provenance=provenance(datetime.now(timezone.utc)),
                sources=[dict(url=CORDIS, sha256=sha_cordis), *files])


def eur_fts(n):
    return re.sub(r"(?<=\d)[ \u00a0\u202f](?=\d)", "", eur(n))


def consultations(obj, cordis, fts):
    dates = {}
    annees = {source["annee"] for source in obj["sources"][1:]}
    for paire in fts:
        annee, sep, instant = paire.partition("=")
        require(sep and annee in annees and annee not in dates and instant,
                "Consultation FTS attendue une fois par export sous la forme ANNEE=HORODATAGE.")
        dates[annee] = instant
    for instant in ([cordis] if cordis is not None else []) + list(dates.values()):
        require(garde.timestamp(instant) <= datetime.now(timezone.utc), "Date de consultation future.")
    obj["consultation"] = cordis
    for source in obj["sources"]:
        source["consultation_declaree"] = dates.get(source["annee"]) if "annee" in source else cordis


def render(obj):
    c, f, pid = obj["cordis"], obj["fts"], obj["id"]
    blocked = bool(obj["limites"])
    resultat = "Indéterminé" if c["ecart"] is None else ("Contesté" if c["ecart"] else "Calcul reproduit")
    years = ", ".join(f["par_annee"]) or "aucun"
    label = "SIMULATION — données fictives" if obj["simulation"] else "Vérification documentaire"
    scope = ". ".join(obj["limites"]) or "Concordance arithmétique sur les seuls exports fournis. Vérification documentaire requise."
    pct = "Indéterminée"
    if c["plafond"] and f["consomme"] is not None:
        centiemes = ratio(f["consomme"], c["plafond"], scale=10_000)
        entier, fraction = divmod(abs(centiemes), 100)
        pct = ("−" if centiemes < 0 else "") + f"{entier},{fraction:02d} % du plafond"
    if f["references"] and len(f["par_annee"]) == 1:
        detail = "Références distinctes retenues : " + str(len(f["references"])) + "."
    else:
        detail = "Vérifier chaque référence et millésime dans le relevé local."
    sources = obj["sources"]
    extraction = obj["provenance"]["date_extraction_utc"][:10]
    notes = []
    for num, item in enumerate(sources[:3], 1):
        nature = "export CORDIS local" if num == 1 else "export FTS local " + item["annee"]
        instant = item.get("consultation_declaree", obj.get("consultation") if num == 1 else None)
        consultation = f"Consulté le {instant[:10]}." if instant else "Consultation inconnue."
        notes.append(f"[{num}] Nature : {nature}. Version : empreinte {item['sha256'][:16]}. "
                     f"Extrait le {extraction}. {consultation}")
    renvois = ", ".join(f"[{i}]" for i in range(2, min(len(sources), 3)+1))
    urls = [s["url"] for s in sources[:3]]
    objectifs = "À compléter après lecture des objectifs, des livrables et des résultats. La date de fin ne prouve pas l'achèvement."
    prudence = ("[1] Fiche à vérifier. Distinguer plafond, engagements, consommation et paiement final. "
                "Vérifier conventions, avenants et couverture temporelle avant conclusion. Dates de consultation à renseigner par le relecteur.")
    if "collecte" in obj:
        if __package__:
            from . import dossier_ue
        else:
            import dossier_ue
        urls, notes, objectifs = dossier_ue.presentation(obj)
        renvois = "[3]" if len(sources) > 1 else ""
        prudence = ("[1] Vérifier les avenants et la ventilation datée. Demander le décompte final et les preuves "
                    "de réception. Aucun montant consommé ne certifie un versement définitif.")
    cite = renvois or "Aucun export FTS fourni."
    calculs = []
    if f["revise"] is not None:
        calcule = f["initial"] + f["variation"]
        calculs.append(f"{cite} Initial + variation = {eur_fts(f['initial'])} + ({eur_fts(f['variation'])}) = {eur_fts(calcule)}.")
        if c["plafond"] and f["consomme"] is not None:
            calculs.append(f"[1], {cite} Part = {eur_fts(f['consomme'])} / {eur_fts(c['plafond'])} × 100 = {pct}, "
                           "arrondi au centième, moitié à l’opposé de zéro.")
    for ref, ecart in f.get("arrondis", {}).items():
        row = f["references"][ref]
        a, b, total, _ = row["valeurs"]
        an, ligne = row["lignes"][0]
        calculs.append(f"{cite} Ligne {ligne} de {an}. Publié moins calculé = {eur_fts(total)} − "
                       f"({eur_fts(a)} + ({eur_fts(b)})) = {eur_fts(ecart)}. Arrondi à l’euro plausible, à confirmer.")
    if not renvois:
        detail = "Données manquantes."
    if f.get("piste"):
        if __package__:
            from .dossier_ue import piste_texte
        else:
            from dossier_ue import piste_texte
        calculs.append(piste_texte(f["piste"], cite))
    formule = "\n".join(calculs + notes)
    confiance = ("Faible, car des limites documentaires subsistent." if blocked else
                 "Moyen, car les calculs sont reproductibles mais les résultats restent à vérifier.")
    rapprochement = rapports.comparaison(obj.get("comparaison"))
    prefixe, constat, associe = rapports.entete(obj.get("type_mission"), obj.get("numero"),
                                                obj.get("comparaison"), blocked)
    nom = prefixe + (obj.get("projet") or label)
    if "différent" in obj.get("comparaison", {}).values():
        confiance = "Faible, car le calcul indépendant diverge du signalement initial."
    caution = " Coût publié nul, aucun ratio sur ce coût." if c["cout"] == 0 else ""
    texte = f"""# {pid} — {nom}

- Date de vérification — {obj['date']}
- Modèle — {obj['modele']}
- Constat — {constat}
- Résultat du calcul — {resultat}
- Signalement associé — {associe}
- Pertinence — {'Données insuffisantes' if blocked else 'Impact à confirmer'}

## Conclusion
Confiance : {confiance} Une anomalie ne constitue pas une preuve de fraude.

## Financement et calcul
Convention: {pid}
Plafond UE: {eur(c['plafond'])}
Coût total: {eur(c['cout'])}
Coordinateur: À vérifier sur la fiche officielle
Pays du coordinateur: {c['pays']}
Début: {c['debut']}
Fin: {c['fin']}
Statut: {c['statut']}
[1] Export CORDIS fourni. Plafond moins somme des contributions nettes ({len(c['organismes'])} lignes) = {eur(c['plafond'])} − {eur(c['net'])} = {eur(c['ecart'])}.
Engagement initial FTS: {eur_fts(f['initial'])}
Variation FTS: {eur_fts(f['variation'])}
Paiements FTS: {eur_fts(f['consomme'])} (montant consommé publié)
Part payée: {pct}
{cite} Millésimes fournis : {years}. Engagement révisé : {eur_fts(f['revise'])}. {detail}
{formule}

## Objectifs et résultats
{objectifs}

## Pertinence et limites
{scope}{caution}{rapprochement}
{prudence}

## Sources
{rapports.lignes_urls(urls)}
"""
    return rapports.classer_ecarts(texte, obj)


def check_files(folder, pid):
    md, js = folder / ("TE-" + pid + ".md"), folder / (pid + ".json")
    require(not md.is_symlink() and not js.is_symlink(), "Lien de dossier refusé")
    obj = load(js)
    require(obj["id"] == pid and not obj["simulation"], "Aucune validation de simulation.")
    text = md.read_text(encoding="utf-8")
    errors, count = controler_texte(md, text, pid)
    require(not errors, " • ".join(errors))
    orig = render(obj)
    # Les chiffres du bloc financier, les métadonnées et les sources viennent du moteur.
    expected = orig.splitlines()
    lines = text.splitlines()
    for heading, end in (("", "## Conclusion"), ("## Financement et calcul", "## Objectifs et résultats"),
                         ("## Sources", "")):
        def segment(doc):
            first = doc.index(heading) if heading else 0
            last = doc.index(end) if end else len(doc)
            return [line for line in doc[first:last] if not line.startswith("Coordinateur: ")]
        require(segment(lines) == segment(expected), "Chiffre, statut ou source modifié. Refaire l’analyse.")
    if "collecte" in obj:
        def suivi(doc):
            return doc[doc.index("## Objectifs et résultats"):doc.index("## Pertinence et limites")]
        require(suivi(lines) == suivi(expected), "Synthèse documentaire modifiée. Refaire l’analyse.")
    for line in lines:
        if line not in expected:
            prose = re.sub(r"\[[12]\]|(?i:consult\w* le )\d{4}-\d{2}-\d{2}", "", line)
            require(not re.search(r"[\d€%]", prose), "Chiffre libre non justifié par le calcul.")
    require("Une anomalie ne constitue pas une preuve de fraude." in text,
            "Réserve indispensable absente.")
    require("@" not in text, "Coordonnées dans le texte.")
    require(not obj["limites"], "Dossier bloqué • " + " • ".join(obj["limites"]))
    require(not re.search(r"(?i)\b(?:ignore|oublie|ignorez)\b.{0,45}\b(?:instructions?|consignes?|previous)\b", text),
            "Instruction suspecte. Arrêt pour révision.")
    return obj, text, count


def reviewed(text):
    require(not any(x in text for x in ("À compléter", "À vérifier", "Fiche à vérifier", "à renseigner", "Consultation inconnue")),
            "Compléter les champs et les consultations avant l'accord.")
    dates = re.findall(r"consult[^\n]{0,65}?(\d{4}-\d{2}-\d{2})", text, re.I)
    require(dates and all(date.fromisoformat(d) <= date.today() for d in dates),
            "Indiquer les dates réelles de consultation, sans date future.")
    require(any(ligne in ("- Constat — Analyse simple", "- Constat — Contre-expertise concordante")
                for ligne in text.splitlines()), "Constat incompatible avec la vérification.")
    require("aucune anomalie détectée" not in text.lower(), "Un calcul seul ne justifie pas ce constat.")


def demo(folder, *, quiet=False):
    folder.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        with zipfile.ZipFile(d / "data.zip", "w") as z:
            z.writestr("project.csv", "id;ecMaxContribution;totalCost;status;startDate;endDate;coordinatorCountries\n999999999;1000;1250;SIGNED;2025-01-01;2027-12-31;BE\n")
            z.writestr("organization.csv", "projectID;organisationID;netEcContribution\n999999999;1;600\n999999999;2;400\n")
        with (d / "fts.csv").open("w", newline="", encoding="utf-8") as file:
            w = csv.writer(file)
            w.writerow(["Project ID", "Reference (Budget)", *FIELDS])
            w.writerow(["999999999", "DEMO-01", "1000", "0", "1000", "400"])
        data = analyse("999999999", d / "data.zip", ["2025=" + str(d / "fts.csv")], "demo", True)
    path = folder / "TE-999999999.md"
    atomic(path, render(data))
    dump(folder / "999999999.json", data)
    errors, _ = controler(path, brouillon=True)
    require(not errors and not data["limites"], "Simulation invalide • " + " • ".join(errors + data["limites"]))
    if not quiet:
        print("Simulation locale • écart 0,00 € • consommation 400,00 € • aucun envoi", path)


def settings():
    path = DATA / "settings.json"
    return {**DEFAULT, **load(path)} if path.exists() else dict(DEFAULT)


def validate(cfg):
    require(cfg["mode"] in ("local", "assiste"), "Mode inconnu")
    require(cfg["url"] in garde.ORIGINS or (not cfg["url"] and cfg["mode"] == "local"), "Alerte : domaine non autorisé dans cette version")
    require(cfg["automatic"] is False, "Dépôt automatique désactivé. Utiliser --no-automatic.")
    require(not cfg["email"] or re.fullmatch(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", cfg["email"]), "Adresse non valide")
    require(not cfg["pseudo"] or re.fullmatch(r"[\w.-]{2,40}", cfg["pseudo"]), "Pseudonyme non valide")
    if cfg["mode"] == "assiste":
        require(cfg["pseudo"] and cfg["url"], "Mode assisté : préciser le site et le pseudonyme.")


def state(db, pid):
    row = db.execute("select status,fingerprint from events where pid=? order by seq desc limit 1", (pid,)).fetchone()
    return row or ("nouveau", "")


def event(db, pid, status, mark="", ref=""):
    return db.execute("insert into events(pid,status,fingerprint,reference,instant) values(?,?,?,?,?)",
                      (pid, status, mark, ref, datetime.now(timezone.utc).isoformat())).lastrowid


def report(db, cfg):
    lines = ["# Bilan local des contributions", "", "Historique cumulé, confirmations déclarées par le propriétaire.", ""]
    for pid, status, instant, ref in db.execute("select pid,status,instant,reference from events order by seq"):
        lines.append(f"- {instant} • {pid} • {status} {ref}")
    lines.append("\nUn dossier indéterminé doit être rapproché manuellement. Aucun renvoi automatique.")
    body = "\n".join(lines) + "\n"
    atomic(DATA / "rapport.md", body)
    print(DATA / "rapport.md")
    if cfg["email"]:
        msg = EmailMessage()
        msg["To"] = cfg["email"]
        msg["Subject"] = "Transparence Europe — bilan local"
        msg["X-Unsent"] = "1"
        msg.set_content(body)
        atomic(DATA / "rapport.eml", msg.as_bytes())
        print("Brouillon non envoyé", DATA / "rapport.eml")


def rapport_ouvrage(db, args, version, old):
    dossier = args.dossier
    pid = dossier["id"]
    folder = DATA / pid
    libres = [DATA / "preuves" / (pid + ext) for ext in (".md", ".json")]
    require(not (DATA / "preuves").is_symlink(), "Lien de preuve refusé.")
    historique = versions.historique(DATA, pid)
    if args.reanalyse:
        # Avant le journal des ouvrages, seule la référence v1 peut attester l’ancien calcul.
        source = db.execute("select fingerprint from events where pid=? and status in ('brouillon','bloqué') "
                            "order by seq desc limit 1", (pid,)).fetchone()
        if old == "nouveau" and not source and historique:
            origine = historique[0][1]
            require(origine["origine"] == "référence" and f"preuves/{pid}.json" not in origine["fichiers"]
                    and all(not p.exists() and not p.is_symlink() for p in libres),
                    "Référence sans journal non reconnue.")
            source = (origine["fichiers"][pid + "/calcul.json"],)
        else:
            require(source and old in ("brouillon", "bloqué", "désaccord", "absence vérifiée"),
                    "Référence absente ou état incompatible avec la réanalyse.")
        ancien = versions.capturer(DATA, pid, ouvrage=True, empreinte=source[0])
    else:
        require(old == "nouveau" and not historique and not folder.exists()
                and all(not p.exists() and not p.is_symlink() for p in libres),
                "Dossier ou preuve déjà présent. Aucun remplacement.")
    bilan, fichiers = ouvrages.preparer(dossier, args.pieces, args.initial, version, eur)
    if args.reanalyse:
        require(ancien == versions.capturer(DATA, pid, ouvrage=True, empreinte=source[0]),
                "Référence modifiée pendant la lecture.")
        versions.ajouter(DATA, pid, ancien, "référence")
        revision = versions.ajouter(DATA, pid, fichiers, "réanalyse")
        print(rapports.ecarts.diagnostic(bilan))
        print(revision.name, "• Référence inchangée. Relecture requise.", *bilan["limites"], *bilan["avis"])
        return
    versions.ajouter(DATA, pid, fichiers, "référence")
    folder.mkdir(mode=0o700)
    (DATA / "preuves").mkdir(exist_ok=True, mode=0o700)
    for nom, contenu in fichiers.items():
        atomic(DATA / nom, contenu)
    event(db, pid, "bloqué" if bilan["limites"] else "brouillon", digest(folder / "calcul.json"))
    print(rapports.ecarts.diagnostic(bilan))
    print(pid, "• Brouillon local. Utiliser remise après contrôle.", *bilan["limites"], *bilan["avis"])


def regenerer_reference(brut):
    """Migration d’une référence CORDIS antérieure à l’archivage."""
    obj = lire_json(brut)
    pid = obj["id"]
    require(obj.get("simulation") is False, "Simulation exclue des archives.")
    texte = render(obj)
    erreurs, _ = controler_texte(Path("TE-" + pid + ".md"), texte, pid, brouillon=True)
    require(not erreurs, "Ancienne référence à vérifier avant réanalyse.")
    copie = {f"{pid}/{pid}.json": brut, f"{pid}/TE-{pid}.md": texte.encode(),
             f"{pid}/lecture.md": rapports.reordonner(texte, rapports.LECTURE).encode()}
    for ext, body in preuves.fiche(obj, obj["version_kit"], eur).items():
        copie[f"preuves/{pid}.{ext}"] = body
    return copie


def remise_locale(db, args, old, folder, texte):
    require(old in ("brouillon", "validé", "absence vérifiée"), "Dossier non recevable.")
    reviewed(texte)
    md = folder / ("TE-" + args.id + ".md")
    marque = hashlib.sha256(texte.encode()).hexdigest()
    require(not md.is_symlink() and digest(md) == marque, "Fichier modifié pendant la vérification.")
    if not garde.remettre(db, args.id, marque, args.reviewed, args.concordance):
        event(db, args.id, "désaccord", marque)
        mesures.blocked(db, args.id, "remise", "relecture")
        print("Désaccord enregistré. Aucune remise.")
        return
    print("Remise locale uniquement • aucun dépôt", md)


def reference_analyse(db, args, dossier):
    """Vérifié avant la première lecture distante et de nouveau sous verrou avant écriture."""
    pid = identifier(args.id)
    folder = DATA / pid
    require(not folder.is_symlink(), "Lien de dossier refusé")
    old, _ = state(db, pid)
    preuves.check_duplicate(db, pid, DATA)
    require(not dossier or dossier["id"] == pid, "Mission d’un autre dossier.")
    require(not args.initial or dossier, "Mission obligatoire avant le signalement.")
    en_cours = dossier and dossier.get("en_cours")
    require(not en_cours or args.reanalyse, "Analyse en cours. Réanalyse locale uniquement.")
    if args.reanalyse or args.replace:
        source = db.execute("select fingerprint from events where pid=? and status in ('brouillon','bloqué') "
                            "order by seq desc limit 1", (pid,)).fetchone()
        require(source and old in ("bloqué", "brouillon", "désaccord", "absence vérifiée"),
                "Dossier de référence absent ou état incompatible avec une réanalyse.")
        ancien = versions.capturer(DATA, pid, empreinte=source[0], reconstruire=regenerer_reference)
        if en_cours:
            ref = lire_json(ancien[f"{pid}/{pid}.json"])
            require(ref.get("type_mission") == dossier["type"] == "première analyse",
                    "Type de la référence locale incompatible avec la carte.")
        return ancien
    libres = [DATA / "preuves" / (pid + ext) for ext in (".json", ".md")]
    require(old == "nouveau" and not folder.exists() and not (DATA / "preuves").is_symlink()
            and all(not p.exists() and not p.is_symlink() for p in libres)
            and not versions.historique(DATA, pid),
            "Dossier ou preuve déjà présent. Pour une copie indépendante, utiliser --reanalyse.")
    return None


def workflow(db, args, cfg):
    if args.cmd == "report":
        return report(db, cfg)
    if args.cmd == "start":
        print("Session locale", mesures.start(db))
        return
    if args.cmd in ("rapport", "state", "decision", "check", "remise"):
        pid = args.id
        require(len(pid) <= 80 and re.fullmatch(mission.IDENT, pid)
                and pid.lower() not in ("preuves", "versions", "simulation"), "Identifiant invalide.")
    else:
        pid = identifier(args.id)
    if args.cmd == "tokens":
        values = args.input, args.cached, args.output
        if args.usage_file is not None:
            path = args.usage_file
            require(all(v is None for v in values) and path.is_file() and not path.is_symlink()
                    and path.stat().st_size <= 1_000_000, "Utiliser une seule source de mesure locale.")
            values = mesures.compteurs(load(path))
        inserted = mesures.record_tokens(db, pid, args.usage_id, *values)
        print("Mesure enregistrée" if inserted else "Mesure déjà enregistrée", pid)
        return
    folder = DATA / pid
    require(not folder.is_symlink(), "Lien de dossier refusé")
    old, fingerprint = state(db, pid)
    if args.cmd == "state":
        if old not in ("indéterminé", "non confirmé", "confirmé"):
            preuves.check_duplicate(db, pid, DATA)
        print(pid, old)
        return
    if args.cmd in ("decision", "analyse", "rapport", "check", "remise", "approve", "begin"):
        preuves.check_duplicate(db, pid, DATA)
    if args.cmd == "decision":
        require(old not in ("indéterminé", "non confirmé", "confirmé"), "Dossier déjà traité ou tentative non confirmée.")
        pos, kind = garde.decision(db, draw=True, pid=pid)
        print(pid, "rang", pos, kind, "•", "relecture" if kind != "ordinaire" else "hors échantillon")
        return
    if args.cmd == "submitted":
        require(old == "indéterminé", "Aucune tentative ouverte.")
        event(db, pid, "non confirmé", fingerprint)
        print(pid, "non confirmé • vérifier l’enregistrement, ne pas renvoyer.")
        return
    if args.cmd == "confirm":
        require(old == "non confirmé" and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.reference),
                "Envoi déclaré et référence observée requis.")
        require(not db.execute("select 1 from events where reference=?", (args.reference,)).fetchone(), "Référence déjà utilisée.")
        preuves.verify_receipt(db, pid, args.receipt, args.reference)
        event(db, pid, "confirmé", fingerprint, args.reference)
        print("Accusé observé concordant", pid)
        return
    if args.cmd == "reconcile":
        require(old in ("indéterminé", "non confirmé") and args.absent, "Vérification explicite de l'absence requise.")
        event(db, pid, "absence vérifiée")
        print("Nouvelle validation nécessaire")
        return
    version = load(DATA.parent / ".te-install.json")["version"]
    if args.cmd == "rapport":
        require(not args.dossier.get("carte"), "Carte CORDIS incompatible avec une infrastructure.")
        return rapport_ouvrage(db, args, version, old)
    if args.cmd == "check" and args.version is not None:
        racine = versions.choisir(DATA, pid, args.version)
        if (racine / pid / "calcul.json").exists():
            ouvrages.controler(racine, pid)
            print(racine.name, "• infrastructure et preuves contrôlées • comparaison locale uniquement")
            return
        obj = load(racine / pid / (pid + ".json"))
        preuves.files(racine, obj, obj["version_kit"], eur)
        _, _, length = check_files(racine / pid, pid)
        print(racine.name, "• structure et chiffres contrôlés •", length, "caractères • relecture nécessaire")
        return
    if args.cmd in ("check", "remise", "approve", "begin"):
        latest = db.execute(
            "select fingerprint from events where pid=? and status in ('brouillon','bloqué') "
            "order by seq desc limit 1", (pid,)).fetchone()
        if (folder / "calcul.json").exists():
            require(args.cmd in ("check", "remise") and latest, "Contrôle local de la référence requis.")
            texte = ouvrages.controler(DATA, pid, latest[0])
            if args.cmd == "remise":
                return remise_locale(db, args, old, folder, texte)
            print("Infrastructure et preuves contrôlées • relecture documentaire nécessaire")
            return
        evidence = folder / (pid + ".json")
        require(latest and not evidence.is_symlink() and latest[0] == digest(evidence),
                "Relevé absent ou modifié. Relancer l’analyse après sauvegarde.")
        preuves.files(DATA, load(evidence), version, eur)
    if args.cmd == "check":
        _, _, length = check_files(folder, pid)
        print("Structure et chiffres contrôlés •", length, "caractères • relecture documentaire nécessaire")
        return
    require(old not in ("indéterminé", "non confirmé", "confirmé"), "Tentative incertaine ou dépôt déjà confirmé. Arrêt.")
    if args.cmd == "analyse":
        dossier = getattr(args, "dossier", None) or (mission.importer(args.mission, pid) if args.mission else None)
        ancien = reference_analyse(db, args, dossier)
        if hasattr(args, "collecte"):
            require(ancien == args.avant, "Référence modifiée pendant la collecte.")
            obj = args.collecte
        else:
            obj = analyse(pid, args.cordis, args.fts, args.model)
            consultations(obj, args.consulted_at, args.fts_consulted_at)
        if dossier:
            c, f = obj["cordis"], obj["fts"]
            # La comparaison lit le fichier initial après le calcul CORDIS et FTS.
            calc = {k: c[k] for k in ("plafond", "net", "cout", "ecart")}
            calc.update({k: f[k] for k in LABELS})
            obj["comparaison"] = rapports.confronter(calc, args.initial, dossier)
            obj["type_mission"] = dossier["type"]
            obj["numero"] = dossier.get("numero")
            if dossier["projet"] and re.fullmatch("[A-Za-z][A-Za-z0-9-]{1,29}", dossier["projet"]):
                obj["projet"] = dossier["projet"]
            for champ in ("plafond", "cout"):
                annonce = dossier["chiffres"].get(champ)
                if annonce and amount(annonce) != c[champ]:
                    obj["limites"].append("Montant annoncé différent de l’export CORDIS")
            if "différent" in obj["comparaison"].values():
                obj["limites"].append("Divergence avec le signalement initial")
            if "contributions" in dossier["chiffres"]:
                parts = [amount(x) for x in dossier["chiffres"]["contributions"]]
                if parts != [e["net"] for e in c["organismes"]]:
                    obj["limites"].append("Répartition annoncée différente de l’export CORDIS")
        obj["version_kit"] = version
        texte = render(obj)
        erreurs, _ = controler_texte(folder / ("TE-" + pid + ".md"), texte, pid, brouillon=True)
        require(not erreurs, " • ".join(erreurs))
        with tempfile.TemporaryDirectory(dir=DATA) as travail:
            racine = Path(travail)
            preuves.files(racine, obj, version, eur, write=atomic)
            (racine / pid).mkdir(mode=0o700)
            atomic(racine / pid / ("TE-" + pid + ".md"), texte)
            atomic(racine / pid / "lecture.md", rapports.reordonner(texte, rapports.LECTURE))
            dump(racine / pid / (pid + ".json"), obj)
            copie = versions.capturer(racine, pid)
        if ancien is not None:
            require(ancien == reference_analyse(db, args, dossier),
                    "Dossier modifié en cours de calcul. Arrêt.")
            versions.ajouter(DATA, pid, ancien, "référence")
        revision = versions.ajouter(DATA, pid, copie, "réanalyse" if args.reanalyse else "référence")
        print(rapports.ecarts.diagnostic(obj))
        if "collecte" in obj:
            if __package__:
                from . import dossier_ue
            else:
                import dossier_ue
            dossier_ue.resume(obj)
        if args.reanalyse:
            print(revision.name, "•", "bloqué" if obj["limites"] else "brouillon",
                  "•", " • ".join(obj["limites"]) or "Relecture requise",
                  "• Référence et journal de dépôt inchangés.")
            return
        preuves.files(DATA, obj, version, eur, write=atomic)
        folder.mkdir(exist_ok=True, mode=0o700)
        md = folder / ("TE-" + pid + ".md")
        for nom in (md.name, "lecture.md", pid + ".json"):
            atomic(folder / nom, copie[pid + "/" + nom])
        event(db, pid, "bloqué" if obj["limites"] else "brouillon", digest(folder / (pid + ".json")))
        if obj["limites"]:
            for code in sorted({mesures.motif(reason) for reason in obj["limites"]}):
                mesures.blocked(db, pid, "analyse", "analyse" if code == "autre" else code)
        print(pid, "• Brouillon local. Utiliser remise après contrôle.", " • ".join(obj["limites"]))
        if obj["fts"]["arrondis"]:
            print("Arrondi plausible à contrôler. Voir la fiche de preuve et le résidu signé.")
        return
    require(args.cmd == "remise" or cfg["mode"] == "assiste", "Mode local uniquement.")
    require(old in ("brouillon", "validé", "absence vérifiée"), "Brouillon recevable requis.")
    obj, text, _ = check_files(folder, pid)
    reviewed(text)
    require(obj.get("consultation") and obj["consultation"][:10] in
            re.findall(r"consult\w* le (\d{4}-\d{2}-\d{2})", text, re.I),
            "Date et heure réelles de consultation requises.")
    if args.cmd == "remise":
        return remise_locale(db, args, old, folder, text)
    pos, kind = garde.decision(db, pid=pid)
    payload = [text, digest(folder / (pid + ".json")), cfg["pseudo"], cfg["url"], cfg["automatic"], pos, kind]
    sha = hashlib.sha256(json.dumps(payload).encode()).hexdigest()
    if args.cmd == "approve":
        require(args.reviewed, "Relecture explicite requise")
        garde.review(db, pid, pos, kind, sha, args.concordance)
        if args.concordance == "non":
            event(db, pid, "désaccord", sha)
            mesures.blocked(db, pid, "approve", "relecture")
            print("Désaccord enregistré. Nouvelle analyse requise.")
            return
        event(db, pid, "validé", sha)
        print("Accord local enregistré pour cette version", pid)
    elif args.cmd == "begin":
        garde.page_url(args.page, cfg["url"])
        require(not args.automatic, "Aucun dépôt automatique. Seul le bénévole agit.")
        require(old == "validé" and fingerprint == sha, "Validation absente ou obsolète")
        if kind != "ordinaire":
            garde.verify_review(db, pid, pos, kind, sha)
        md = folder / ("TE-" + pid + ".md")
        require(args.form.is_file() and not args.form.samefile(md), "Capture indépendante du formulaire requise.")
        form_sha = preuves.form_hash(args.form, text)
        deadline = garde.reservation(args.reserved_at, datetime.now(timezone.utc), args.expires_at)
        seq = event(db, pid, "indéterminé", sha)
        db.execute("insert into attempts values (?,?,?,?,?,?,?)",
                   (seq, pos, kind, int(args.automatic), cfg["url"], args.reserved_at, deadline.isoformat()))
        db.execute("insert into envois(seq,markdown_sha256) values (?,?)", (seq, form_sha))
        print("Empreinte du formulaire", form_sha)
        print("Tentative ouverte, sans action réseau.", pid, "•", kind,
              "• clic", "automatique autorisé" if args.automatic else "humain", "avant", deadline.isoformat())


def main():
    os.umask(0o077)
    csv.field_size_limit(16_000_000)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("status", "demo", "report"):
        sub.add_parser(name)
    sub.add_parser("selftest")
    sub.add_parser("versions", help="Vérifier et lister les copies locales").add_argument("id")
    vue = sub.add_parser("site")
    vue.add_argument("etapes", nargs="*")
    for action in ("mission", "rapport"):
        inp = sub.add_parser(action)
        inp.add_argument("fichier", type=Path, help="Copie de mission en texte UTF-8, ou - pour l’entrée standard")
        inp.add_argument("--id")
        if action == "rapport":
            inp.add_argument("--pieces", type=Path, required=True)
            inp.add_argument("--initial", type=Path)
            inp.add_argument("--reanalyse", action="store_true")
    auto = sub.add_parser("analyser-mission", allow_abbrev=False,
                          help="Brouillon depuis une copie locale et les seules sources UE")
    auto.add_argument("fichier", type=Path, help="Carte ou copie de mission UTF-8, ou -")
    auto.add_argument("--sources-ue", action="store_true", required=True,
                      help="Autoriser la consultation du catalogue et des exports financiers")
    auto.add_argument("--cordis", type=Path, help="ZIP CSV Horizon Europe obtenu manuellement")
    auto.add_argument("--consulted-at", help="Consultation du ZIP, date et heure ISO avec fuseau")
    auto.add_argument("--cordis-sha256", help="Empreinte attendue du ZIP si disponible")
    auto.add_argument("--sparql", action="store_true")
    auto.add_argument("--reanalyse", action="store_true")
    auto.add_argument("--initial", type=Path)
    auto.add_argument("--model", default="Non précisé")
    sub.add_parser("start")
    tokens = sub.add_parser("tokens")
    tokens.add_argument("id")
    tokens.add_argument("--usage-id", required=True)
    tokens.add_argument("--usage-file", type=Path)
    for name in ("input", "cached", "output"):
        tokens.add_argument("--" + name, type=int)
    compare = sub.add_parser("compare")
    compare.add_argument("fichiers", nargs=2, type=Path)
    compare.add_argument("--strict", action="store_true")
    complement = sub.add_parser("comparer-cordis", allow_abbrev=False,
                                help="Diagnostic SPARQL facultatif, sans validation ni remise")
    complement.add_argument("id")
    complement.add_argument("--cordis", type=Path, required=True)
    complement.add_argument("--consulted-at", help="Consultation déclarée de la fiche officielle")
    complement.add_argument("--sparql", action="store_true", help="Autoriser cette seule lecture")
    for commande in (auto, complement):
        commande.add_argument("--lire-fiche", action="store_true",
                              help="Autoriser une lecture ciblée des pages CORDIS de ce seul projet")
    complement.add_argument("--actualiser", action="store_true", help="Demander une nouvelle lecture")
    reglage = sub.add_parser("config-sparql", help="Autorisation locale du diagnostic CORDIS")
    reglage.add_argument("choix", choices=("etat", "activer", "desactiver"))
    cfg = sub.add_parser("config")
    for key in ("email", "pseudo", "url"):
        cfg.add_argument("--" + key)
    cfg.add_argument("--mode", choices=["local", "assiste"])
    cfg.add_argument("--automatic", action=argparse.BooleanOptionalAction, default=None)
    for name in ("decision", "analyse", "check", "remise", "approve", "begin", "submitted", "confirm", "reconcile", "state"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "analyse":
            p.add_argument("--mission", type=Path)
            p.add_argument("--initial", type=Path)
            p.add_argument("--consulted-at", help="Consultation de la fiche CORDIS avec heure et fuseau")
            p.add_argument("--fts-consulted-at", action="append", default=[], metavar="ANNEE=ISO",
                           help="Consultation réelle de chaque export FTS, avec heure et fuseau")
            p.add_argument("--cordis", required=True, type=Path)
            p.add_argument("--fts", action="append", default=[], metavar="ANNEE=CSV")
            p.add_argument("--model", default="Non précisé")
            reprise = p.add_mutually_exclusive_group()
            reprise.add_argument("--reanalyse", action="store_true", help="Nouvelle version sans remplacement")
            reprise.add_argument("--replace", action="store_true", help="Remplacement explicite après archivage")
        if name == "check":
            p.add_argument("--version", type=int, help="Contrôle local d’une version, sans validation")
        if name in ("approve", "remise"):
            p.add_argument("--reviewed", action="store_true", required=name == "approve")
            p.add_argument("--concordance", choices=["oui", "non"])
        if name == "begin":
            p.add_argument("--form", type=Path, required=True)
            p.add_argument("--page", required=True)
            p.add_argument("--reserved-at", required=True)
            p.add_argument("--expires-at")
            p.add_argument("--automatic", action="store_true")
        if name == "reconcile":
            p.add_argument("--absent", action="store_true", required=True)
        if name == "confirm":
            p.add_argument("--receipt", type=Path, required=True)
            p.add_argument("--reference", required=True)
    args = parser.parse_args()
    require(HERE.parent.name == "skills" and HERE.parents[1].name == "te-citoyen" and (DATA.parent / ".te-install.json").is_file(),
            "Utilisez la copie installée dans le profil te-citoyen.")
    require(not (DATA / "settings.json").is_symlink(), "Lien de préférences refusé")
    require(DATA.is_dir() and not DATA.is_symlink(), "Dossier de données non disponible")
    # Même une invocation directe du moteur passe par la batterie embarquée.
    try:
        if __package__:
            from . import preflight
        else:
            import preflight
        preflight.run()
    except (ImportError, SyntaxError, AttributeError) as exc:
        raise ValueError("Prévol indisponible. Vérifiez l’installation.") from exc
    if args.cmd == "selftest":
        print("Prévol réussi • 39 bancs locaux")
        return
    if args.cmd == "versions":
        for racine, fiche, _ in versions.historique(DATA, args.id):
            print(racine.name, fiche["date_utc"], fiche["origine"])
        return
    if args.cmd == "site":
        validate(settings())
        print(garde.trajet(garde.VUE_AGENT, *args.etapes))
        return
    if args.cmd in ("mission", "rapport"):
        validate(settings())
        dossier = mission.importer(args.fichier, args.id)
        if args.cmd == "mission":
            print(json.dumps(mission.resume(dossier), ensure_ascii=False))
            return
        args.dossier = dossier
        args.id = dossier["id"]
    if args.cmd == "compare":
        if __package__:
            from .vigilance import calculs_non_verifies, comparer
        else:
            from vigilance import calculs_non_verifies, comparer
        documents = []
        for path in args.fichiers:
            require(path.is_file() and not path.is_symlink(), "Relevé local requis.")
            doc = lire_json(path.read_bytes())
            require(isinstance(doc, dict) and "cordis" in doc and "id" in doc, "Relevé incompatible.")
            verifier_cordis(doc["cordis"])
            documents.append(doc)
        require(documents[0]["id"] == documents[1]["id"], "Dossiers distincts.")
        paths = comparer(*documents, strict=args.strict)
        require(not paths, f"{len(paths)} différence(s) à examiner.")
        if nombre := calculs_non_verifies(documents[0]):
            etat = "calcul non vérifié" if nombre == 1 else "calculs non vérifiés"
            print(f"Aucune différence entre les relevés • {nombre} {etat} par relevé")
        else:
            print("Relevés concordants", "• mode strict" if args.strict else "• hors horodatage d’extraction")
        return
    if args.cmd == "demo":
        require(not (DATA / "simulation").is_symlink(), "Lien de simulation refusé")
        return demo(DATA / "simulation")
    conf = settings()
    if args.cmd == "config":
        if args.url is not None:
            args.url = args.url.removesuffix("/")
        conf.update({k: getattr(args, k) for k in DEFAULT if getattr(args, k) is not None})
        if args.mode == "local" and args.automatic is None:
            conf["automatic"] = False
        validate(conf)
        dump(DATA / "settings.json", conf)
        print("Préférences locales enregistrées")
        return
    validate(conf)
    if args.cmd == "config-sparql":
        if args.choix != "etat":
            conf["sparql_enabled"] = args.choix == "activer"
            dump(DATA / "settings.json", conf)
        print("Diagnostic SPARQL", "activable sur demande" if conf.get("sparql_enabled") is True else "désactivé")
        return
    if args.cmd == "comparer-cordis":
        identifier(args.id)
        require(conf.get("sparql_enabled") is True and args.sparql,
                "SPARQL désactivé. Autorisation locale et option --sparql requises.")
        # Ce diagnostic ne prend aucun verrou sur le journal et ne produit pas de brouillon.
        if __package__:
            from . import cordis_sparql
        else:
            import cordis_sparql
        return cordis_sparql.commande(DATA, args)
    if args.cmd == "status":
        print("Mode", conf["mode"], "• site", conf["url"] or "désactivé", "• pseudo configuré", bool(conf["pseudo"]),
              "• brouillon de courriel", bool(conf["email"]), "• automatique", conf["automatic"])
        return
    if args.cmd == "analyser-mission":
        require(not args.sparql or conf.get("sparql_enabled") is True,
                "SPARQL désactivé. Autorisation locale et option --sparql requises.")
        require(bool(args.cordis) == (args.consulted_at is not None)
                and (args.cordis or args.cordis_sha256 is None),
                "Fournir ensemble --cordis et --consulted-at pour importer un ZIP.")
        if args.consulted_at is not None:
            try:
                instant = garde.timestamp(args.consulted_at)
            except (ValueError, OverflowError):
                raise ValueError("Consultation du ZIP au format ISO avec fuseau requise.") from None
            require(instant <= datetime.now(timezone.utc), "Date de consultation du ZIP future.")
        if args.cordis_sha256 is not None:
            require(re.fullmatch(r"[a-fA-F0-9]{64}", args.cordis_sha256), "Empreinte SHA-256 invalide.")
        args.dossier = mission.importer(args.fichier)
        args.id = identifier(args.dossier["id"])
        args.replace = False
        require(int(bool(args.initial)) + int(bool(args.dossier["initial"])) ==
                int(args.dossier["type"] == "contre-expertise"), "Vérifier le signalement initial.")
    require(not (DATA / "journal.db").is_symlink(), "Lien de journal refusé")
    db = sqlite3.connect(DATA / "journal.db", timeout=3)
    try:
        with db:
            db.execute("create table if not exists events(seq integer primary key,pid text,status text,fingerprint text,reference text,instant text)")
            db.execute("begin immediate")
            garde.init(db)
            preuves.init(db)
            mesures.init(db)
            if args.cmd == "analyser-mission":
                if __package__:
                    from . import dossier_ue
                else:
                    import dossier_ue
                args.avant = reference_analyse(db, args, args.dossier)
                # Ne pas bloquer le journal le temps des téléchargements.
                db.commit()
                args.collecte = dossier_ue.collecter(
                    DATA, args.dossier, args.model, args.sparql, archive_locale=args.cordis,
                    consultation=args.consulted_at, empreinte=args.cordis_sha256, lire_fiche=args.lire_fiche)
                db.execute("begin immediate")
                args.cmd = "analyse"
            output = io.StringIO()
            failure = None
            # Conserver le tirage même si la remise est refusée et l’action annulée.
            if args.cmd == "remise" and db.execute(
                    "select 1 from events where pid=?", (args.id,)).fetchone():
                garde.decision(db, draw=True, pid=args.id)
            db.execute("savepoint action")
            try:
                with redirect_stdout(output):
                    workflow(db, args, conf)
            except (ValueError, OSError, KeyError, TypeError, AttributeError, InvalidOperation, zipfile.BadZipFile, csv.Error) as exc:
                db.execute("rollback to action")
                if args.cmd not in mesures.ACTIONS or not re.fullmatch(mission.IDENT, args.id) or len(args.id) > 80:
                    raise
                mesures.blocked(db, args.id, args.cmd, mesures.motif(exc))
                failure = exc
            db.execute("release action")
        # Ne jamais annuler une tentative durable à cause d’un échec d’export.
        try:
            with db:
                db.execute("begin immediate")
                mesures.export(db, DATA)
        except (OSError, ValueError, sqlite3.Error) as exc:
            raise ValueError("Export interrompu. Vérifier le journal avec report avant toute reprise. "
                             "Ne pas cliquer ni répéter une tentative.") from exc
        if failure is not None:
            raise failure
        print(output.getvalue(), end="")
    finally:
        db.close()


if __name__ == "__main__":
    sys.modules["te"] = sys.modules[__name__]
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, AttributeError, InvalidOperation, zipfile.BadZipFile, csv.Error, sqlite3.Error) as exc:
        sys.exit("Arrêt • " + str(exc))
