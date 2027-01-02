"""Extraire une page physique d’un PDF texte local, sans télécharger ni transmettre de document."""
import argparse
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import selectors
import shutil
import stat
import subprocess
import sys
import tempfile
from time import monotonic
import unicodedata
from urllib.parse import urlsplit

if __package__:
    from .mission import classement
    from .privacy import nom_url, possible_name
else:
    from mission import classement
    from privacy import nom_url, possible_name

MAX_PDF = 16 * 1024 * 1024
MAX_TEXTE = 64 * 1024
MAX_PAGES = 2000
ACTIF = re.compile(
    rb"/(?:JS|JavaScript|Launch|OpenAction|AA|EmbeddedFiles?|RichMedia|XFA|AcroForm|"
    rb"SubmitForm|ImportData|GoToR|GoToE|Encrypt|Filespec|Sound|Movie)\b", re.I)
COORDONNEES = re.compile(
    r"@|://|\bwww\.|\b(?:mail|courriel|t[ée]l(?:[ée]phone)?|mobile|IBAN|signataire)\s*[:.]"
    r"|\+\d(?:[ .()/-]*\d){7,}|\b0\d(?:[ .()/-]*\d){7,}\b|\b[A-Z]{2}\d\d(?: *\w){10,30}\b", re.I)


def _source(url, page, consultation):
    if type(page) is not int or not 1 <= page <= MAX_PAGES:
        raise ValueError("Numéro de page physique invalide.")
    try:
        jour = date.fromisoformat(consultation)
    except (ValueError, TypeError):
        raise ValueError("Date de consultation requise au format AAAA-MM-JJ.") from None
    if jour.isoformat() != consultation or jour > date.today():
        raise ValueError("Indiquer la date réelle de consultation, sans date future.")
    try:
        officiel = classement(url, ()) == "UE"
        lien = urlsplit(url)
        officiel = officiel or lien.hostname in {"eib.org", "www.eib.org"}
        if (officiel and not nom_url(url) and "?" not in url and "#" not in url
                and re.fullmatch(r"/(?:[a-zA-Z0-9_/.-]|%20)+\.[Pp][Dd][Ff]", lien.path)
                and not set(lien.path.split("/")[1:]) & {"", ".", ".."}):
            return f"{url}#page={page}"
    except (ValueError, TypeError):
        pass
    raise ValueError("URL directe du PDF officiel requise, sans paramètres, fragment ou nom de personne.")


def _lire(pdf):
    if pdf.is_symlink() or not pdf.is_file():
        raise ValueError("Un PDF local ordinaire sans lien symbolique est requis.")
    with os.fdopen(os.open(pdf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_PDF:
            raise ValueError("PDF vide ou trop volumineux.")
        brut = f.read(MAX_PDF + 1)
    if (len(brut) != info.st_size or not brut.startswith(b"%PDF-")
            or not brut.rstrip().endswith(b"%%EOF")):
        raise ValueError("PDF illisible, incomplet ou modifié.")
    # Détecter aussi les noms PDF échappés, par exemple /Java#53cript.
    for token in re.finditer(rb"/[A-Za-z0-9#]{1,128}", brut):
        nom = token[0]
        if b"#" in nom:
            nom = re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m[1], 16)]), nom)
        if ACTIF.fullmatch(nom):
            raise ValueError("PDF chiffré, interactif ou avec contenu actif refusé.")
    return brut


def _poppler(nom, options, document, dossier):
    # Exécutables locaux fixes. Le nom du document et l’URL ne sont jamais des arguments.
    outil = shutil.which(nom, path="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/opt/local/bin")
    if not outil:
        raise ValueError("Poppler absent. Installer localement pdfinfo et pdftotext ou lire le PDF à la main.")
    document.seek(0)
    sortie = bytearray()
    fin = monotonic() + 12
    with subprocess.Popen([outil, *options], stdin=document, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env={"LC_ALL": "C", "HOME": dossier}, cwd=dossier) as proc:
        try:
            with selectors.DefaultSelector() as flux:
                for f in (proc.stdout, proc.stderr):
                    flux.register(f, selectors.EVENT_READ)
                while flux.get_map():
                    if monotonic() >= fin:
                        raise ValueError("Lecture du PDF trop longue.")
                    for cle, _ in flux.select(max(0, fin - monotonic())):
                        bloc = os.read(cle.fd, 8192)
                        if not bloc:
                            flux.unregister(cle.fileobj)
                        elif cle.fileobj is proc.stderr or len(sortie) + len(bloc) > MAX_TEXTE:
                            raise ValueError("PDF illisible, suspect ou trop volumineux.")
                        else:
                            sortie.extend(bloc)
            if proc.wait(timeout=max(0, fin - monotonic())):
                raise ValueError("PDF chiffré ou illisible.")
        except BaseException:
            proc.kill()
            raise
    return sortie.decode("utf-8", errors="strict")


def _page(brut, page):
    with tempfile.TemporaryDirectory() as dossier, tempfile.TemporaryFile(dir=dossier) as doc:
        doc.write(brut)
        info = _poppler("pdfinfo", ["-"], doc, dossier)
        champs = {}
        for nom in ("Pages", "Encrypted", "Form", "JavaScript"):
            valeurs = re.findall(rf"^{nom}:[ \t]*(.*)$", info, re.M)
            if len(valeurs) != 1:
                raise ValueError("Caractéristiques du PDF absentes ou ambiguës.")
            champs[nom] = valeurs[0].strip()
        if champs["Encrypted"] != "no" or champs["Form"] != "none" or champs["JavaScript"] != "no":
            raise ValueError("PDF chiffré, interactif ou avec contenu actif refusé.")
        if not re.fullmatch(r"[0-9]{1,4}", champs["Pages"]) or not page <= int(champs["Pages"]) <= MAX_PAGES:
            raise ValueError("Page inexistante ou PDF trop long.")
        texte = _poppler("pdftotext", ["-f", str(page), "-l", str(page), "-enc", "UTF-8",
                                       "-eol", "unix", "-nopgbrk", "-layout", "-", "-"], doc, dossier)
    if ("\ufffd" in texte or any(c not in "\n\t" and unicodedata.category(c).startswith("C") for c in texte)
            or not any(c.isalpha() for c in texte)):
        raise ValueError("Page scannée, sans texte exploitable ou illisible. Lecture manuelle nécessaire.")
    texte = "\n".join(l.strip() for l in texte.strip().splitlines())
    # Une unité en fin de ligne n’est pas le premier mot du nom de la ligne suivante.
    controle = re.sub(r"(?<=\d)[ \t\u00a0\u202f]*EUR\b", "|", texte)
    if possible_name(controle) or COORDONNEES.search(unicodedata.normalize("NFKC", texte)):
        raise ValueError("Nom, coordonnées ou lien possibles. Aucun extrait conservé.")
    return texte


def extraire(pdf, page, url, consultation, sortie):
    """Le bénévole doit encore vérifier le texte, l'origine et le périmètre."""
    if os.name != "posix":
        raise ValueError("Extraction locale disponible sur macOS, Linux ou WSL.")
    source = _source(url, page, consultation)
    if (not re.fullmatch(r"[a-zA-Z0-9_-][a-zA-Z0-9_.-]{0,74}\.txt", sortie.name)
            or nom_url("https://europa.eu/" + sortie.name) or sortie.parent.is_symlink()):
        raise ValueError("Nom de sortie neutre requis, par exemple extrait.txt.")
    brut = _lire(pdf)
    texte = _page(brut, page)
    empreinte = sha256(brut).hexdigest()
    repere = f"Page physique {page}"
    instant = datetime.now(timezone.utc).isoformat()
    extrait = (f"{source}\n{repere}\nConsultation {consultation}\nExtraction UTC {instant}\n"
               f"PDF SHA-256 {empreinte}\n\n{texte}\n").encode()
    # Le fichier final ne doit pas être partiel ni remplacer un fichier ou un lien.
    with tempfile.NamedTemporaryFile(dir=sortie.parent) as f:
        f.write(extrait)
        f.flush()
        os.link(f.name, sortie)
    return {"source": {"url": source, "date": consultation, "extrait": sortie.name},
            "repere": repere, "page_physique": page, "extraction_utc": instant, "pdf_sha256": empreinte,
            "extrait_sha256": sha256(extrait).hexdigest(), "origine_authentifiee": False,
            "avis": "Relire la page et confirmer la source. Aucun montant validé automatiquement."}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", required=True, help="Page physique, à partir de 1.")
    parser.add_argument("--url", required=True)
    parser.add_argument("--date", required=True, help="Consultation effective AAAA-MM-JJ.")
    parser.add_argument("--sortie", required=True, type=Path, help="Nouveau fichier .txt.")
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[1-9][0-9]{0,3}", args.page):
            raise ValueError("Numéro de page physique invalide.")
        print(json.dumps(extraire(args.pdf, int(args.page), args.url, args.date, args.sortie), ensure_ascii=False))
    except (OSError, UnicodeError, subprocess.SubprocessError):
        print("Lecture ou écriture impossible. Vérifier le PDF et choisir un fichier de sortie inédit.", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
