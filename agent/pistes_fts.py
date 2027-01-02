"""Indices FTS tirés du libellé. Ils restent séparés du rapprochement exact."""
import re
import unicodedata


def _normaliser(s):
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


# Seuls des codes budgétaires structurés sont repris dans les preuves.
_CODE = re.compile(r"(?:[A-Z]{1,3}[./-])?[0-9]{1,18}(?:[./-][0-9]{1,12}){0,4}")
_NUMERO = re.compile(r"(?<!\w)[0-9]{5,12}(?!\w)")


class Pistes:
    def __init__(self, pid, convention=None):
        self.convention = convention
        self.pid = pid
        self.mention = re.compile(r"(?<!\w)" + pid + r"(?!\w)")
        self.entete = re.compile(r"^\s*" + pid + r"(?:\s+[-–—]\s+|\s*:\s+)\S")
        self.par_annee = {}
        self.autres = set()
        self.limites = set()
        self.lignes = 0

    def observer(self, annee, ligne, row, champs, montant):
        """Traiter une ligne dont le champ Project ID ne correspond pas exactement."""
        ref = row["Reference (Budget)"].strip()
        sujet = row.get("Subject of grant or contract", "")
        sigle = row.get("Project Acronym", "")
        sans_id = row["Project ID"].strip().casefold() in ("", "n/a", "n/a - not applicable")
        if not sans_id or not any(self.pid in t and self.mention.search(t) for t in (sujet, sigle)):
            # Une ligne hors cible partageant la même référence rend son total ambigu.
            if re.fullmatch(r"[A-Za-z0-9._/-]{1,70}", ref):
                self.autres.add(ref)
            return
        self.lignes += 1
        refs = self.par_annee.setdefault(annee, {})
        if (not self.entete.match(sujet) or
                any(n != self.pid for n in _NUMERO.findall(sujet + " " + sigle))):
            self.limites.add("Libellé FTS ambigu")
            return
        if self.convention is not None:
            sigle_zip, titre_zip = self.convention
            morceaux = re.split(r"\s+[-–—]\s+|\s*:\s+", sujet.strip(), maxsplit=2)
            if (not sigle_zip or not titre_zip or len(morceaux) != 3
                    or _normaliser(morceaux[1]) != _normaliser(sigle_zip)
                    or _normaliser(morceaux[2]) != _normaliser(titre_zip)
                    or _normaliser(sigle) not in ("", "n/a", "n/a - not applicable", _normaliser(sigle_zip))):
                self.limites.add("Libellé différent ou non comparable au titre et au sigle de la convention")
                return
        if not _CODE.fullmatch(ref):
            self.limites.add("Référence budgétaire de la piste absente ou ambiguë")
            return
        try:
            valeurs = [montant(row[k], True) for k in champs]
        except ValueError:
            valeurs = [None] * 4
        if None in valeurs:
            self.limites.add("Montant de la piste FTS manquant ou illisible")
        else:
            initial, variation, revise, consomme = valeurs
            if initial < 0 or initial + variation != revise or not 0 <= consomme <= revise:
                self.limites.add("Montants de la piste FTS incohérents")
        detail = refs.setdefault(ref, {"valeurs": valeurs, "lignes": []})
        if detail["valeurs"] != valeurs:
            self.limites.add("Montants divergents pour une même référence de la piste FTS")
            detail["valeurs"] = [None] * 4
        detail["lignes"].append([annee, ligne])

    def bilan(self, exactes, conflits, libelles):
        """Comparer deux millésimes séparément, sans jamais combiner leurs chiffres."""
        annees = {a for d in exactes.values() for a, _ in d["lignes"]}
        annee_exacte = next(iter(annees)) if len(annees) == 1 else None
        annee = next(iter(self.par_annee)) if len(self.par_annee) == 1 else None
        refs = self.par_annee.get(annee, {})
        if not annee:
            self.limites.add("Plusieurs millésimes de pistes FTS")
        if any(self.autres.intersection(r) for r in self.par_annee.values()):
            self.limites.add("Référence budgétaire partagée avec une ligne hors cible")
        etat = "absente"
        if exactes:
            commun = refs.keys() & exactes.keys()
            if conflits or any(refs[k]["valeurs"] != exactes[k]["valeurs"] for k in commun):
                etat = "conflit"
                self.limites.add("Divergence avec le relevé FTS exact")
            elif (annee_exacte and annee_exacte != annee and not self.limites
                  and refs.keys() == exactes.keys()):
                etat = "concordante"
            else:
                etat = "partielle"
                self.limites.add("Correspondance FTS partielle ou non indépendante")
        totaux = {k: sum(r["valeurs"][i] for r in refs.values()) if refs and not self.limites else None
                  for i, k in enumerate(libelles)}
        piste = dict(annee=annee, lignes=self.lignes, references=refs, limites=sorted(self.limites),
                     concordance_titre=bool(self.convention and refs and not self.limites),
                     corroboration=etat, annee_exacte=annee_exacte, **totaux)
        if not annee:
            piste["par_annee"] = self.par_annee
        return piste
