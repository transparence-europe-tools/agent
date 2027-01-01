"""Bancs locaux B01 à B39. Inspiration et écarts dans docs/ecarts-vigilance.md.

Fixtures fictives en mémoire. Ni profil, ni réseau, ni fichiers temporaires.
"""
from __future__ import annotations

import io
import json
import zipfile
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP, localcontext
from types import SimpleNamespace

if __package__:
    from .vigilance import HORIZON, comparer, empreinte, lire_json, ratio, require_python, verifier
else:
    from vigilance import HORIZON, comparer, empreinte, lire_json, ratio, require_python, verifier

PID = "999999907"
ENTETE = "projectID;organisationID;netEcContribution;name"
A = f"{PID};X;65.75;ATELIER FICTIF 01"
B = f"{PID};Y;34.25;ATELIER FICTIF 02"


def _dossier(te, lignes=(A, B), *, entete=ENTETE, bom="", chemin="", titre="Projet fictif",
             seconde=0, avant="", **regles):
    contenu = io.BytesIO()
    contenu.name = "/fictif/interne/extrait.zip"
    with zipfile.ZipFile(contenu, "w") as z:
        z.writestr(chemin + "project.csv", bom +
                   "id;ecMaxContribution;totalCost;status;startDate;endDate;title\n" + avant +
                   f'{PID};100;160;SIGNED;2025-01-01;2028-01-31;"{titre}"\n')
        z.writestr(chemin + "organization.csv", bom + entete + "\n" + "\n".join(lignes) + "\n")
    limites = set()
    c = te.cordis(PID, contenu, limites, regles=replace(HORIZON, **regles))
    instant = datetime(2026, 1, 1, 12, 0, seconde, tzinfo=timezone.utc)
    return {"cordis": c, "limites": sorted(limites), "provenance": te.provenance(instant)}


def _egal(obtenu, attendu):
    if type(obtenu) is not type(attendu) or obtenu != attendu:
        raise ValueError("Résultat inattendu.")


def _refus(motif, action, *args, **kwargs):
    try:
        action(*args, **kwargs)
    except ValueError as exc:
        if motif.lower() in str(exc).lower():
            return
        raise
    raise ValueError("Refus attendu pour " + motif)


def _claim(ident="c", **champs):
    return {"id": ident, **(champs or {"question": "Plafond"})}


def _avis(ident="c", **champs):
    return {"claims": [_claim(ident, **champs)]}


def b01(te):
    with localcontext() as contexte:
        contexte.prec = 60
        for n in (-17, -1, 0, 1, 17, 10**25 + 1):
            for d in (-8, 8, 32, 71):
                exact = (Decimal(n) * 100 / d).to_integral_value(rounding=ROUND_HALF_UP)
                _egal(ratio(n, d), int(exact))


def b02(te):
    doc = lire_json(json.dumps(_dossier(te)).encode())
    verifier(doc)
    doc["cordis"]["net"] += 1
    _refus("incohérent", verifier, doc)


def b03(te):
    doc = _dossier(te)
    c = doc["cordis"]
    _egal((c["net"], c["ecart"], c["ratio_centiemes"]), (10_000, 0, 63))
    _egal(doc["provenance"]["origine_authentifiee"], False)
    _egal(doc["limites"], [])


def b04(te):
    _refus("colonnes absentes", _dossier, te, entete=ENTETE.replace("netEcContribution", "inconnu"))


def b05(te):
    _refus("forme", _dossier, te, [A.replace(".", ",")], forme=r"[0-9]+(?:\.[0-9]+)?")


def b06(te):
    _egal(comparer(_dossier(te), _dossier(te)), [])


def b07(te):
    doc = _dossier(te)
    doc["cordis"]["net"] += 1
    _egal(comparer(_dossier(te), doc), ["/cordis/net"])


def b08(te):
    # Demi-unité positive, négative, valeurs immédiatement adjacentes et grandes valeurs.
    for n, d, attendu in ((1, 8, 13), (3, 8, 38), (1, 16, 6), (1, 200, 1), (1, 201, 0),
                          (101, 200, 51), (0, 7, 0), (99, 100, 99), (10**23, 4, 25 * 10**23)):
        for signe in (-1, 1):
            _egal(ratio(signe * n, d), signe * attendu)
            _egal(ratio(n, signe * d), signe * attendu)
    _refus("nul", ratio, 7, 0)
    _egal(ratio(1, 32, 10_000), 313)


def b09(te):
    doc = _dossier(te, [A, B.replace("34.25", "")])
    c = doc["cordis"]
    _egal((c["net"], c["ecart"], c["ratio_centiemes"]), (None, None, 63))
    _egal(doc["limites"], ["Données CORDIS incomplètes"])


def b10(te):
    c = _dossier(te, [A.replace("65.75", "100")])["cordis"]
    _egal((c["part_unique"], c["net"]), (True, 10_000))


def b11(te):
    titre = "Essai de lecture fictif"
    _egal(_dossier(te, titre=titre)["cordis"]["titre_sha256"], empreinte(titre))


def b12(te):
    _egal(comparer(_avis(), _avis(question="Total")), ["/claims/Plafond", "/claims/Total"])


def b13(te):
    _refus("négatif", _dossier, te, [A.replace("65.75", "-1")])
    _egal(te.amount("-2.25", True), -225)


def b14(te):
    _refus("calculs", _dossier, te, calculs=())
    _refus("encodage", _dossier, te, encodage="inconnu")
    _egal(_dossier(te, calculs=("somme", "ratio"))["cordis"]["ecart"], None)
    _refus("régime", _dossier, te, regime_ecart=None)


def b15(te):
    chemins = comparer(_dossier(te), _dossier(te, [B, A]))
    _egal(len(chemins), 4)
    _egal(all(p.endswith(("/ligne", "/ligne_debut")) for p in chemins), True)


def b16(te):
    titre = "Projet\nsur plusieurs\nlignes"
    for options, bornes in (({"titre": titre, "avant": "999999908;a;b;c;d;e;f\n"}, (3, 5)),
                            ({"titre": titre}, (2, 4)), ({}, (2, 2))):
        c = _dossier(te, **options)["cordis"]
        _egal((c["ligne_debut"], c["ligne"]), bornes)


def b17(te):
    require_python()
    _refus("3.11", require_python, object())


def b18(te):
    canon = _avis(**{"question visée": "Plafond"})
    _egal(comparer(canon, _avis(question_visee="Plafond")), [])
    _egal(len(comparer(canon, _avis(question_visee="Coût"))), 2)


def b19(te):
    c = _dossier(te, bom="\ufeff")["cordis"]
    _egal(c["fichiers_bom"], ["project.csv", "organization.csv"])
    _egal(c["net"], 10_000)


def b20(te):
    doc = json.dumps(_dossier(te))
    _egal(any(m in doc for m in ("/fictif/", "extrait.zip", "ATELIER FICTIF")), False)


def b21(te):
    _egal(_dossier(te, revision="0.0.7")["cordis"]["revision"], "0.0.7")


def b22(te):
    def avis(ident):
        d = _avis(ident)
        d["hypotheses"] = [{"claim_id": ident, "arguments_for": [ident], "arguments_against": [ident]}]
        return d
    _egal(comparer(avis("x"), avis("y")), [])


def b23(te):
    c = _dossier(te, prefixe="test-", question="Coût ?")["cordis"]
    _egal(c["question"], "Coût ?")
    _egal(c["organismes"][0]["cle"], "test-" + empreinte("X"))


def b24(te):
    claims = [_claim(i, question="Q" * 70 + i) for i in ("a", "b")]
    def avis(ordre):
        return {"claims": claims, "hypotheses": [{"claim_id": "a", "arguments_for": ordre}]}
    _egal(comparer(avis(["a", "b"]), avis(["b", "a"])),
          ["/hypotheses/0/arguments_for/0", "/hypotheses/0/arguments_for/1"])


def b25(te):
    _egal(comparer(_avis(), _avis(**{"question visée": "Plafond", "question_visee": "Plafond"})), [])


def b26(te):
    autre = _avis(**{"question visée": "Plafond", "question_visee": "Coût"})
    _egal(comparer(_avis(), autre), ["/claims/Plafond/question_visee"])


def b27(te):
    _refus("colonne nette", _dossier, te, partenaires=("projectID",))


def b28(te):
    _refus("2 à 3", _dossier, te, cardinalite=(2, 3))


def b29(te):
    st = SimpleNamespace(st_dev=1, st_ino=3, st_size=5, st_mtime_ns=7, st_ctime_ns=9)
    path = SimpleNamespace(stat=lambda: st)
    original = te.source_etat(path)
    st.st_ino += 1
    _refus("modifié", te.source_stable, path, original)


def b30(te):
    _refus("chemin", _dossier, te, chemin="../")


def b31(te):
    _refus("dupliquées", _dossier, te, entete=ENTETE + ";name")


def b32(te):
    _refus("forme", _dossier, te, forme=r"[0-9]{9}")


def b33(te):
    doc = {}
    for _ in range(600):
        doc = {"a": doc}
    _refus("profondeur", verifier, doc)
    _refus("profondeur", comparer, doc, {})
    _refus("profondeur", lire_json, b"[" * 600 + b"]" * 600)


def b34(te):
    a, b = _dossier(te), _dossier(te, seconde=7)
    _egal(comparer(a, b), [])
    _egal(comparer(a, b, strict=True), ["/provenance/date_extraction_utc"])
    b["cordis"]["net"] += 1
    _egal(comparer(a, b), ["/cordis/net"])
    b["provenance"]["date_consultation"] = "2026-01-02"
    _egal(comparer(a, b), ["/cordis/net", "/provenance/date_consultation"])


def b35(te):
    doc = {"claims": [_claim(), _claim(question="Coût")]}
    _refus("dupliqué", comparer, doc, {})
    _refus("dupliqué", verifier, doc)


def b36(te):
    _egal(comparer(_avis(), _avis(question_visee="Plafond", question="Coût")), ["/claims/Plafond/question"])


def b37(te):
    chemins = comparer(_dossier(te), _dossier(te, [A.replace("01", "99"), B]))
    _egal(chemins, ["/cordis/organismes/organisme-" + empreinte("X") + "/libelle_sha256"])


def b38(te):
    _refus("UTF-8", lire_json, b'{"x":"\xff"}')
    _refus("numérique", te.identifier, "99999²")


def b39(te):
    for doc in ({}, {"claims": []}):
        _egal(verifier(doc), "Aucune affirmation")
        _refus("hypothèse", verifier, dict(doc, hypotheses=[{"claim_id": "absent"}]))


def run():
    """Arrêt au premier refus. Le nombre de bancs est imposé même si un test disparaît."""
    nom = "initialisation"
    try:
        if __package__:
            from . import te
        else:
            import te
        for numero in range(1, 40):
            nom = f"b{numero:02d}"
            globals()[nom](te)
    except Exception as exc:
        raise ValueError(f"Prévol interrompu ({nom.upper()}) • {exc}") from exc
