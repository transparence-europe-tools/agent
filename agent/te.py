"""Vérification locale Horizon Europe. Aucune requête réseau ni soumission."""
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

if __package__:
    from .check_md import controler, controler_texte
else:
    from check_md import controler, controler_texte

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "te-data"
CORDIS = "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip"
FTS = "https://ec.europa.eu/budget/financial-transparency-system/download/{}_FTS_dataset_en.csv"
SITE = "https://transparence-europe.eu"
FIELDS = ("Commitment contracted amount (EUR) (A)", "Additional/Reduced amount (EUR) (B)",
          "Commitment total amount (EUR) (A+B)", "Commitment consumed amount (EUR)")
LABELS = ("initial", "variation", "revise", "consomme")
DEFAULT = {"pseudo": "", "email": "", "url": "", "mode": "local"}


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def digest(path):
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
    return json.loads(path.read_text(encoding="utf-8"))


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


def rows(stream, sep, needed, match=None):
    # Les textes libres des exports Horizon peuvent contenir des guillemets
    # non échappés. Ne jamais réparer silencieusement la ligne ciblée.
    reader = csv.reader(stream, delimiter=sep, strict=match is None)
    cols = [" ".join(c.split()) for c in next(reader, [])]
    require(len(cols) == len(set(cols)) and set(needed) <= set(cols), "Colonnes absentes ou dupliquées. Vérifier le format de l'export.")
    if match is not None:
        index = cols.index(needed[0])
    for row in reader:
        if not row:
            continue
        if match is not None and len(row) > index and row[index].strip() != match:
            continue
        require(len(row) == len(cols), "Colonnes incohérentes, ligne " + str(reader.line_num))
        yield reader.line_num, dict(zip(cols, row))


def from_zip(archive, filename, needed, pid):
    hits = [n for n in archive.namelist() if n.split("/")[-1].lower() == filename]
    require(len(hits) == 1, filename + " absent ou ambigu.")
    require(archive.getinfo(hits[0]).file_size <= 4_000_000_000, "Fichier décompressé trop grand.")
    with archive.open(hits[0]) as src, io.TextIOWrapper(src, encoding="utf-8-sig", newline="") as stream:
        yield from rows(stream, ";", needed, pid)


def cordis(pid, path, limits):
    with zipfile.ZipFile(path) as z:
        projects = [(n, r) for n, r in from_zip(z, "project.csv", ("id", "ecMaxContribution", "totalCost"), pid)
                    if r["id"].strip() == pid]
        require(len(projects) == 1, "Convention absente ou ambiguë dans project.csv.")
        line, p = projects[0]
        ceiling, cost = amount(p["ecMaxContribution"]), amount(p["totalCost"])
        people = []
        unique = set()
        coordinators = []
        for n, r in from_zip(z, "organization.csv", ("projectID", "netEcContribution"), pid):
            if r["projectID"].strip() != pid:
                continue
            key = r.get("organisationID") or r.get("organizationID") or r.get("id")
            if not key or key in unique:
                limits.add("Identifiant d'organisme manquant ou répété")
            unique.add(key)
            people.append({"ligne": n, "net": amount(r["netEcContribution"])})
            if r.get("role", "").strip().lower() == "coordinator":
                coordinators.append(r.get("country", "").strip())
            if any(r.get(k, "").strip().lower() in ("true", "1", "yes") for k in ("endOfParticipation", "terminated")):
                limits.add("Participation terminée à examiner")
    net = sum(i["net"] for i in people) if people and all(i["net"] is not None for i in people) else None
    if ceiling is None or cost is None or net is None:
        limits.add("Données CORDIS incomplètes")
    gap = None if ceiling is None or net is None else ceiling - net
    if gap:
        limits.add("Écart interne CORDIS à expliquer")
    status = p.get("status", "").strip().upper()
    if status not in ("SIGNED", "CLOSED", "TERMINATED", "ONGOING"):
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
    return dict(plafond=ceiling, cout=cost, net=net, ecart=gap, ligne=line, organismes=people,
                statut=status, debut=dates[0], fin=dates[1],
                pays=country if re.fullmatch("[A-Z]{2}", country) else "À vérifier")


def read_fts(pid, pairs, limits):
    sources, refs, years, per_year = [], {}, set(), {}
    for spec in pairs:
        year, sep, filename = spec.partition("=")
        require(sep and re.fullmatch("20[0-9]{2}", year) and year not in years, "FTS attendu une fois par année sous la forme 2025=fichier.csv.")
        years.add(year)
        path = Path(filename)
        sources.append({"url": FTS.format(year), "sha256": digest(path), "annee": year})
        annual = {}
        with path.open(encoding="utf-8-sig", newline="") as file:
            for line, row in rows(file, ",", ("Project ID", "Reference (Budget)", *FIELDS)):
                require(row.get("Year", "").strip() in ("", year), "Millésime FTS incohérent.")
                key = row["Project ID"].strip()
                if key != pid:
                    if key in ("", "N/A", "N/A - Not applicable") and any(
                            re.search(r"(?<![A-Za-z0-9])" + pid + r"(?![A-Za-z0-9])", row.get(col, ""))
                            for col in ("Subject of grant or contract", "Project Acronym")):
                        limits.add("Piste textuelle FTS non confirmée")
                    continue
                ref = row["Reference (Budget)"].strip()
                if not re.fullmatch(r"[A-Za-z0-9._/-]{1,70}", ref) or ref.upper() in ("N/A", "NULL"):
                    limits.add("Référence budgétaire absente ou invalide")
                    continue
                vals = [amount(row[k], True) for k in FIELDS]
                if None in vals or vals[0] + vals[1] != vals[2]:
                    limits.add("Montants FTS absents ou incohérents")
                prev = refs.setdefault(ref, {"valeurs": vals, "lignes": []})
                if prev["valeurs"] != vals:
                    limits.add("Conflit de montants pour une même référence FTS")
                prev["lignes"].append([year, line])
                annual[ref] = vals
        per_year[year] = sorted(annual)
    if not refs:
        limits.add("Aucun rapprochement FTS exact")
    ambiguous = any("FTS" in l or "budgétaire" in l for l in limits)
    totals = {label: None if ambiguous else sum(v["valeurs"][i] for v in refs.values())
              for i, label in enumerate(LABELS)}
    if len([y for y in per_year.values() if y]) > 1:
        limits.add("Plusieurs millésimes FTS à rapprocher séparément")
        totals = dict.fromkeys(LABELS)
    return sources, dict(references=refs, par_annee=per_year, **totals)


def analyse(pid, path, pairs, model, demo=False):
    identifier(pid)
    require(re.fullmatch(r"[\w./+: -]{1,60}", model) and model.strip(), "Nom de modèle invalide.")
    limits = set()
    c = cordis(pid, path, limits)
    files, f = read_fts(pid, pairs, limits)
    if c["plafond"] is not None and f["revise"] is not None and c["plafond"] != f["revise"]:
        limits.add("Engagement révisé et plafond à rapprocher")
    if f["consomme"] is not None and not 0 <= f["consomme"] <= f["revise"]:
        limits.add("Consommation à examiner")
    return dict(id=pid, format_version=1, date=date.today().isoformat(), modele=model, simulation=demo,
                unite="centime EUR", cordis=c, fts=f, limites=sorted(limits),
                sources=[dict(url=CORDIS, sha256=digest(path)), *files])


def render(obj):
    c, f, pid = obj["cordis"], obj["fts"], obj["id"]
    blocked = bool(obj["limites"])
    missing = c["ecart"] is None
    years = ", ".join(f["par_annee"]) or "aucun"
    label = "SIMULATION — données fictives" if obj["simulation"] else "Vérification documentaire"
    scope = ". ".join(obj["limites"]) or "Concordance arithmétique sur les seuls exports fournis. Vérification documentaire requise."
    pct = "Indéterminée"
    if c["plafond"] and f["consomme"] is not None:
        pct = str(round(Decimal(f["consomme"]) * 100 / c["plafond"], 2)).replace(".", ",") + " % du plafond"
    if f["references"] and len(f["par_annee"]) == 1:
        detail = "Références distinctes retenues : " + str(len(f["references"])) + "."
    else:
        detail = "Vérifier chaque référence et millésime dans le relevé local."
    target = next((s["url"] for s in obj["sources"][1:] if f["par_annee"].get(s["annee"])), None)
    if not target and len(obj["sources"]) > 1:
        target = obj["sources"][1]["url"]
    cite = "[2] Export FTS fourni." if target else "Aucun export FTS fourni."
    caution = " Coût publié nul, aucun ratio sur ce coût." if c["cout"] == 0 else ""
    return f"""# {pid} — {label}

- Date de vérification — {obj['date']}
- Modèle — {obj['modele']}
- Constat — Analyse simple
- Résultat du calcul — {'Indéterminé' if missing else 'Calcul reproduit'}
- Signalement associé — Aucun
- Pertinence — {'Données insuffisantes' if blocked else 'Impact à confirmer'}

## Conclusion
{scope}
Le calcul ne permet pas à lui seul de conclure sur la régularité du projet.{caution} Une anomalie ne constitue pas une preuve de fraude.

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
Engagement initial FTS: {eur(f['initial'])}
Variation FTS: {eur(f['variation'])}
Paiements FTS: {eur(f['consomme'])} (montant consommé publié)
Part payée: {pct}
{cite} Millésimes fournis : {years}. Engagement révisé : {eur(f['revise'])}. {detail}

## Objectifs et résultats
À compléter après lecture des objectifs, des livrables et des résultats. La date de fin ne prouve pas l'achèvement.

## Pertinence et limites
[3] Fiche à vérifier. Distinguer plafond, engagements, consommation et paiement final. Vérifier conventions, avenants et couverture temporelle avant conclusion. Dates de consultation à renseigner par le relecteur.

## Sources
[1] {CORDIS}
[2] {target or 'Non utilisée'}
[3] https://cordis.europa.eu/project/id/{pid}/fr
"""


def check_files(folder, pid):
    md, js = folder / ("TE-" + pid + ".md"), folder / (pid + ".json")
    require(not md.is_symlink() and not js.is_symlink(), "Lien de dossier refusé")
    obj = load(js)
    require(obj["id"] == pid and not obj["simulation"], "Aucune validation de simulation.")
    text = md.read_text(encoding="utf-8")
    errors, count = controler_texte(md, text, pid)
    require(not errors, " • ".join(errors))
    orig = render(obj)
    for line in orig.splitlines():
        if line.startswith(("Plafond UE:", "Coût total:", "Convention:", "Engagement initial FTS:", "Variation FTS:",
                            "Paiements FTS:", "Part payée:", "[1] Export", "[2] Export", "[1] https:", "[2] https:", "[3] https:")):
            require(line in text.splitlines(), "Chiffre ou source modifié. Refaire l'analyse.")
    require(not re.search(r"[\w.+-]+@[\w.-]+\.\w+|https?://(?!cordis\.europa\.eu/|ec\.europa\.eu/)", text),
            "Coordonnées ou lien externe dans le texte.")
    require(not obj["limites"], "Dossier bloqué • " + " • ".join(obj["limites"]))
    require(not re.search(r"(?i)\b(?:ignore|oublie|ignorez)\b.{0,45}\b(?:instructions?|consignes?|previous)\b", text),
            "Instruction suspecte. Arrêt pour révision.")
    return obj, text, count


def reviewed(text):
    require(not any(x in text for x in ("À compléter", "À vérifier", "Fiche à vérifier", "à renseigner")),
            "Compléter les champs et les consultations avant l'accord.")
    dates = re.findall(r"consult[^\n]{0,65}?(\d{4}-\d{2}-\d{2})", text, re.I)
    require(dates and all(date.fromisoformat(d) <= date.today() for d in dates),
            "Indiquer les dates réelles de consultation, sans date future.")
    require("- Constat — Analyse simple" in text.splitlines(), "Ce kit ne valide que les analyses simples.")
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
    errors, _ = controler(path)
    require(not errors and not data["limites"], "Simulation invalide • " + " • ".join(errors + data["limites"]))
    if not quiet:
        print("Simulation locale • écart 0,00 € • consommation 400,00 € • aucun envoi", path)


def settings():
    path = DATA / "settings.json"
    return load(path) if path.exists() else dict(DEFAULT)


def validate(cfg):
    require(cfg["mode"] in ("local", "assiste"), "Mode inconnu")
    require(cfg["url"] in ("", SITE), "Domaine non autorisé dans cette version")
    require(not cfg["email"] or re.fullmatch(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", cfg["email"]), "Adresse non valide")
    require(not cfg["pseudo"] or re.fullmatch(r"[\w.-]{2,40}", cfg["pseudo"]), "Pseudonyme non valide")
    if cfg["mode"] == "assiste":
        require(cfg["pseudo"] and cfg["url"], "Mode assisté : préciser le site et le pseudonyme.")


def state(db, pid):
    row = db.execute("select status,fingerprint from events where pid=? order by seq desc limit 1", (pid,)).fetchone()
    return row or ("nouveau", "")


def event(db, pid, status, mark="", ref=""):
    db.execute("insert into events(pid,status,fingerprint,reference,instant) values(?,?,?,?,?)",
               (pid, status, mark, ref, datetime.now(timezone.utc).isoformat()))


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


def workflow(db, args, cfg):
    if args.cmd == "report":
        return report(db, cfg)
    pid = identifier(args.id)
    folder = DATA / pid
    require(not folder.is_symlink(), "Lien de dossier refusé")
    old, fingerprint = state(db, pid)
    if args.cmd == "state":
        print(pid, old)
        return
    if args.cmd == "confirm":
        require(old == "indéterminé" and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", args.reference),
                "Attente d'une contribution indéterminée et d'une référence observée.")
        require(not db.execute("select 1 from events where reference=?", (args.reference,)).fetchone(), "Référence déjà utilisée.")
        event(db, pid, "confirmé", fingerprint, args.reference)
        print("Confirmation déclarée", pid)
        return
    if args.cmd == "reconcile":
        require(old == "indéterminé" and args.absent, "Vérification explicite de l'absence requise.")
        event(db, pid, "absence vérifiée")
        print("Nouvelle validation nécessaire")
        return
    if args.cmd in ("check", "approve", "begin"):
        latest = db.execute(
            "select fingerprint from events where pid=? and status in ('brouillon','bloqué') "
            "order by seq desc limit 1", (pid,)).fetchone()
        evidence = folder / (pid + ".json")
        require(latest and not evidence.is_symlink() and latest[0] == digest(evidence),
                "Relevé absent ou modifié. Relancer l’analyse après sauvegarde.")
    if args.cmd == "check":
        _, _, length = check_files(folder, pid)
        print("Structure et chiffres contrôlés •", length, "caractères • relecture documentaire nécessaire")
        return
    require(old not in ("indéterminé", "confirmé"), "Tentative incertaine ou dépôt déjà confirmé. Arrêt.")
    if args.cmd == "analyse":
        require(not any((folder / name).exists() for name in (pid + ".json", "TE-" + pid + ".md")) or args.replace,
                "Dossier existant. Sauvegarder les annotations avant --replace.")
        obj = analyse(pid, args.cordis, args.fts, args.model)
        folder.mkdir(exist_ok=True)
        md = folder / ("TE-" + pid + ".md")
        atomic(md, render(obj))
        dump(folder / (pid + ".json"), obj)
        event(db, pid, "bloqué" if obj["limites"] else "brouillon", digest(folder / (pid + ".json")))
        print(md, "•", " • ".join(obj["limites"]) or "Relecture requise")
        return
    require(cfg["mode"] == "assiste", "Mode local uniquement.")
    require(old in ("brouillon", "validé", "absence vérifiée"), "Brouillon recevable requis.")
    _, text, _ = check_files(folder, pid)
    reviewed(text)
    sha = hashlib.sha256((text + digest(folder / (pid + ".json")) + cfg["pseudo"] + cfg["url"]).encode()).hexdigest()
    if args.cmd == "approve":
        require(args.reviewed, "Relecture explicite requise")
        event(db, pid, "validé", sha)
        print("Accord local enregistré pour cette version", pid)
    elif args.cmd == "begin":
        require(old == "validé" and sha == fingerprint, "Validation absente ou obsolète")
        event(db, pid, "indéterminé", sha)
        print("Tentative ouverte, sans action réseau. Clic final réservé au propriétaire.", pid)


def main():
    os.umask(0o077)
    csv.field_size_limit(16_000_000)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("status", "demo", "report"):
        sub.add_parser(name)
    cfg = sub.add_parser("config")
    for key in ("email", "pseudo", "url"):
        cfg.add_argument("--" + key)
    cfg.add_argument("--mode", choices=["local", "assiste"])
    for name in ("analyse", "check", "approve", "begin", "confirm", "reconcile", "state"):
        p = sub.add_parser(name)
        p.add_argument("id")
        if name == "analyse":
            p.add_argument("--cordis", required=True, type=Path)
            p.add_argument("--fts", action="append", default=[], metavar="ANNEE=CSV")
            p.add_argument("--model", default="Non précisé")
            p.add_argument("--replace", action="store_true")
        if name == "approve":
            p.add_argument("--reviewed", action="store_true", required=True)
        if name == "reconcile":
            p.add_argument("--absent", action="store_true", required=True)
        if name == "confirm":
            p.add_argument("--reference", required=True)
    args = parser.parse_args()
    require(HERE.parent.name == "skills" and HERE.parents[1].name == "te-citoyen" and (DATA.parent / ".te-install.json").is_file(),
            "Utilisez la copie installée dans le profil te-citoyen.")
    require(not (DATA / "settings.json").is_symlink(), "Lien de préférences refusé")
    require(DATA.is_dir() and not DATA.is_symlink(), "Dossier de données non disponible")
    if args.cmd == "demo":
        require(not (DATA / "simulation").is_symlink(), "Lien de simulation refusé")
        return demo(DATA / "simulation")
    conf = settings()
    if args.cmd == "config":
        if args.url is not None:
            args.url = args.url.strip().rstrip("/")
        conf.update({k: getattr(args, k) for k in DEFAULT if getattr(args, k) is not None})
        validate(conf)
        dump(DATA / "settings.json", conf)
        print("Préférences locales enregistrées")
        return
    validate(conf)
    if args.cmd == "status":
        print("Mode", conf["mode"], "• site", conf["url"] or "désactivé", "• pseudo configuré", bool(conf["pseudo"]),
              "• brouillon de courriel", bool(conf["email"]))
        return
    require(not (DATA / "journal.db").is_symlink(), "Lien de journal refusé")
    db = sqlite3.connect(DATA / "journal.db", timeout=3)
    try:
        with db:
            db.execute("create table if not exists events(seq integer primary key,pid text,status text,fingerprint text,reference text,instant text)")
            db.execute("begin immediate")
            workflow(db, args, conf)
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, InvalidOperation, zipfile.BadZipFile, csv.Error, sqlite3.Error) as exc:
        sys.exit("Arrêt • " + str(exc))
