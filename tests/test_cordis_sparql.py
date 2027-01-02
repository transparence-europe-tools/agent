"""Recoupement EURIO entièrement fictif. Les sockets sont interdites."""
import json
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import UUID
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import cordis_http
import cordis_sparql as diagnostic
import eurio

PID = "999999907"
TITRE = "ENONCE FICTIF NON EXPORTABLE"
ID_A, ID_B = "999888777", "999888778"
CHAMPS = {
    "projet": "id p titre debut fin cout deviseCout subvention aide deviseAide",
    "roles": "id p role fonction organisme refOrg part montant valeur devise",
}


def uri(ressource, i):
    return f"http://data.europa.eu/s66/resource/{ressource}/{UUID(int=i)}"


def role(n, ref, montant, fonction):
    return dict(id=PID, p=uri("projects", 1), role=uri("organisationroles", n), fonction=fonction,
                organisme=uri("organisations", n), refOrg=ref, part=uri("grantpayments", n),
                montant=uri("monetaryamounts", n), valeur=montant, devise="EUR")


def reponse(cle, lignes):
    def cellule(v):
        return {"type": "uri" if v.startswith("http") else "literal", "value": v}
    return json.dumps({"head": {"vars": CHAMPS[cle].split()},
                       "results": {"bindings": [{k: cellule(v) for k, v in r.items()} for r in lignes]}}).encode()


def fiche(a="60,25", b="39,75", tiers=False, rcn="7000002"):
    def ligne(ref, net, enfant=False):
        classe = " c-part-info__child" if enfant else ""
        return (f'<div class="c-organisation c-part-info{classe}">'
                '<div class="c-part-info__title">ORGANISME FICTIF</div>'
                '<div class="c-part-info__subtitle c-part-info__subtitle-alt">'
                'Contribution nette de l’UE<span><div>Texte explicatif € 999,99</div></span></div>'
                f'<div class="c-part-info__content">€ {net}</div>'
                f'<div data-organizationrcn="{ref}"></div>'
                '<div class="c-part-info__subtitle">Coût total</div>'
                '<div class="c-part-info__content">€ 777,77</div></div>')
    return (f'<html><head><link rel="canonical" href="https://cordis.europa.eu/project/id/{PID}/fr">'
            '</head><body><div class="c-project-info__overall">€ 160,00</div>'
            '<div class="c-project-info__eu">€ 100,00</div><h3>Coordinateur</h3>'
            + ligne("7000001", a) + '<h3>Participants (1)</h3>'
            + ligne(rcn, b, tiers) + '</body></html>').encode()


class Diagnostic(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("socket.socket", side_effect=AssertionError("Réseau interdit")))
        self.racine = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.dossier = self.racine / ".cordis-sparql" / PID
        self.archive = self.racine / "fictif.zip"
        self.projet = dict(id=PID, p=uri("projects", 1), titre=TITRE, debut="2025-01-01", fin="2026-12-31",
                           cout="160.00", deviseCout="EUR", subvention=uri("grants", 1),
                           aide="100", deviseAide="EUR")
        self.a = role(1, ID_A, "60.25", "coordinator")
        self.b = role(2, ID_B, "39.75", "participant")
        self.zip()
        self.lire = self.enterContext(patch.object(cordis_http, "lire"))
        self.lecture_fiche = self.enterContext(patch.object(cordis_http, "lire_fiche", return_value=fiche()))

    def zip(self, a="60.25;60.25", b="39.75;39.75", second=ID_B, fonction="participant", rcn="7000002"):
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("project.csv", "id;title;startDate;endDate;status;totalCost;ecMaxContribution\n"
                       f"{PID};{TITRE};2025-01-01;2026-12-31;SIGNED;160;100\n")
            z.writestr("organization.csv", "projectID;organisationID;rcn;role;ecContribution;netEcContribution;name\n"
                       f"{PID};{ID_A};7000001;coordinator;{a};ORGANISME FICTIF A\n"
                       f"{PID};{second};{rcn};{fonction};{b};ORGANISME FICTIF B\n")

    def lancer(self, roles=None, projets=None, **kw):
        self.lire.side_effect = [reponse("projet", [self.projet] if projets is None else projets),
                                 reponse("roles", [self.a, self.b] if roles is None else roles)]
        kw.setdefault("lire_fiche", True)
        return diagnostic.comparer(self.racine, PID, self.archive, **kw)

    def test_sans_accord_pour_la_fiche_meme_si_le_graphe_repond(self):
        self.lire.side_effect = [reponse("projet", [self.projet]), reponse("roles", [self.a, self.b])]
        doc = diagnostic.comparer(self.racine, PID, self.archive)
        self.assertEqual(doc["etat"], "contrôle partiel")
        self.assertFalse(doc["limites"])
        self.assertEqual(doc["fiche"]["etat"], "non consultée")
        self.assertNotIn("tentative_utc", doc["fiche"])
        self.assertNotIn("net_total", doc["fiche"])
        self.assertEqual(doc["beneficiaires"]["bruts_compares"], 2)
        self.assertFalse(doc["remise_autorisee"])
        for option in (1, "oui", None):
            with self.subTest(option=option), self.assertRaises(ValueError):
                diagnostic.comparer(self.racine, PID, self.archive, lire_fiche=option)
        self.lecture_fiche.assert_not_called()
        self.assertEqual(self.lire.call_count, 2)

    def test_select_fixes_et_id_ascii(self):
        for pid in ('99999" } SERVICE', "０００００", "99999\n", "1234", "0" * 13, "+99999", " 99999"):
            with self.subTest(pid=pid), self.assertRaises(ValueError):
                diagnostic.comparer(self.racine, pid, self.archive)
        self.lire.assert_not_called()
        self.lecture_fiche.assert_not_called()
        self.assertFalse(self.dossier.exists())
        p, r = [eurio.requete(PID, cle) for cle in CHAMPS]
        for texte in (p, r):
            self.assertIn('VALUES ?id { "' + PID + '" }', texte)
            self.assertRegex(texte, r"SELECT DISTINCT .*\nWHERE")
            self.assertRegex(texte, r"LIMIT [0-9]+\s*$")
            self.assertNotRegex(texte, r"(?i)legalName|contact|email|isNet|SERVICE|INSERT|DELETE|UPDATE")
        self.assertNotIn("hasInvolvedParty", p)
        self.assertNotIn("hasTotalCost", r)
        self.assertIn("(e:isFundedBy|^e:funds) ?subvention", p)
        for chemin in ("e:hasInvolvedParty|^e:isInvolvedIn", "e:hasBeneficiary|^e:isBeneficiaryOf",
                       "?p (e:isFundedBy|^e:funds)/(e:hasPayment|^e:isPaymentOf) ?part",
                       "e:isRoleOf|^e:hasRole", "e:isRecipientOf|^e:hasRecipient"):
            self.assertIn(chemin, r)
        self.assertNotIn("?organisme a e:Organisation", r)
        self.assertIn("FILTER NOT EXISTS { ?organisme a e:Person }", r)

    def test_concordance_au_centime_sans_validation_ni_identifiants_bruts(self):
        doc = self.lancer([self.b, self.a], consultation="2025-01-03T08:15:00Z")
        self.assertEqual(doc["limites"], [])
        self.assertFalse(doc["remise_autorisee"])
        self.assertEqual(doc["avertissements"], [])
        self.assertEqual(doc["fiche"]["net_total"], 10000)
        self.assertEqual(doc["fiche"]["sha256"], sha256(fiche()).hexdigest())
        self.assertEqual([o["ecart_avec_net"] for o in doc["fiche"]["organismes"]], [0, 0])
        self.assertNotEqual(doc["fiche"]["consultation_utc"], doc["fiche"]["consultation_declaree"])
        self.assertEqual(doc["zip"]["net_total"], 10000)
        self.assertEqual(doc["zip"]["project.csv"]["totalCost"], 16000)
        self.assertEqual([r["montant_eurio"] for r in doc["beneficiaires"]["comparaisons"]], [6025, 3975])
        self.assertEqual(doc["fiche"]["url"], f"https://cordis.europa.eu/project/id/{PID}/fr")
        self.assertEqual(doc["fiche"]["consultation_declaree"], "2025-01-03T08:15:00Z")
        self.assertEqual(doc["zip"]["sha256"], sha256(self.archive.read_bytes()).hexdigest())
        for i, cle in enumerate(CHAMPS):
            q = doc["eurio"][cle]
            self.assertEqual(q["url"], cordis_http.ENDPOINT)
            self.assertEqual(q["requete"], self.lire.call_args_list[i].args[0])
            self.assertLessEqual(q["consultation_utc"], doc["comparaison_utc"])
        self.assertEqual(len(list(self.dossier.glob("*.json"))), 2)
        for f in self.dossier.iterdir():
            self.assertFalse(f.stat().st_mode & 0o077)
            for texte in (TITRE, "ORGANISME FICTIF", "Texte explicatif", ID_A, ID_B,
                          '"7000001"', '"7000002"', str(self.archive)):
                self.assertNotIn(texte, f.read_text())

    def test_brut_et_net_avec_tiers_dont_le_montant_eurio_est_zero(self):
        self.zip("100;60,25", "0;39.75", fonction="thirdParty")
        self.a["valeur"] = "100"
        self.b.update(valeur="0", fonction="third party")
        self.lecture_fiche.return_value = fiche(tiers=True)
        doc = self.lancer()
        self.assertEqual(doc["etat"], "concordance numérique")
        self.assertFalse(doc["limites"] or doc["avertissements"])
        self.assertEqual(doc["zip"]["net_total"], 10000)
        details = doc["beneficiaires"]["comparaisons"]
        self.assertEqual([r["ecart_avec_brut"] for r in details], [0, 0])
        self.assertTrue(all("ecart_avec_net" not in r for r in details))
        self.assertEqual([r["ecart_avec_net"] for r in doc["fiche"]["organismes"]], [0, 0])
        self.assertEqual(details[1]["montant_eurio"], 0)
        self.assertEqual(doc["beneficiaires"]["bruts_compares"], 2)
        self.assertEqual(doc["beneficiaires"]["net_zip_sans_rapprochement"], 0)

    def test_meme_montant_sans_pic_ne_suffit_pas(self):
        del self.b["refOrg"]
        doc = self.lancer()
        self.assertEqual(doc["etat"], "contrôle partiel")
        self.assertTrue(doc["avertissements"])
        self.assertEqual(doc["limites"], [])
        b = doc["beneficiaires"]
        self.assertEqual(b["identifiants_rapproches"], 1)
        self.assertEqual(b["net_zip_sans_rapprochement"], 3975)
        self.assertEqual(b["roles_non_rapproches"], [self.b["role"]])
        self.assertIsNone(b["comparaisons"][1]["montant_eurio"])
        self.assertEqual(doc["eurio"]["roles"]["lignes"][1]["valeur"], 3975)

    def test_pas_de_ventilation_par_difference_ni_de_zero_implicite(self):
        self.zip(b="39.75;")
        doc = self.lancer()
        self.assertIsNone(doc["zip"]["net_total"])
        self.assertIsNone(doc["fiche"]["organismes"][1]["ecart_avec_net"])
        self.assertEqual(doc["etat"], "non vérifié")
        self.zip(b=";39.75")
        self.assertIn("Contribution brute ou nette absente du ZIP", self.lancer()["limites"])
        self.zip()
        del self.b["valeur"]
        doc = self.lancer(actualiser=True)
        self.assertIsNone(doc["beneficiaires"]["comparaisons"][1]["ecart_avec_brut"])
        self.assertEqual(doc["etat"], "contrôle partiel")

    def test_doublon_zip_et_ligne_sans_id(self):
        for second in (ID_A, "", "ORG"):
            with self.subTest(second=second):
                self.zip(second=second)
                doc = self.lancer()
                self.assertIsNone(doc["zip"]["net_total"])
                self.assertIsNone(doc["beneficiaires"]["net_zip_sans_rapprochement"])
                self.assertEqual(doc["etat"], "non vérifié")

    def test_net_seul_et_aucune_correspondance_numerique(self):
        self.zip("100;60.25", "0;39.75", fonction="thirdParty")
        self.b.update(fonction="thirdParty", valeur="1.01")
        self.lecture_fiche.return_value = fiche(tiers=True)
        doc = self.lancer()
        self.assertEqual(doc["etat"], "non vérifié")
        self.assertEqual([r["ecart_avec_brut"] for r in doc["beneficiaires"]["comparaisons"]],
                         [-3975, 101])

    def test_doublon_exact_ne_multiplie_ni_parts_ni_plafond(self):
        doc = self.lancer([self.a, self.a, self.b], [self.projet, self.projet])
        self.assertEqual(doc["limites"], [])
        self.assertEqual(doc["beneficiaires"]["roles_eurio"], 2)
        self.assertEqual(len(doc["eurio"]["projet"]["lignes"]), 1)

    def test_ressource_ou_identifiant_partage_entre_roles(self):
        for cle in ("role", "organisme", "refOrg", "part", "montant"):
            with self.subTest(cle=cle):
                doc = self.lancer([self.a, {**self.b, cle: self.a[cle]}], actualiser=True)
                self.assertEqual(doc["etat"], "non vérifié")
                self.assertEqual(doc["beneficiaires"]["identifiants_rapproches"], 0)
                self.assertTrue(all(r["montant_eurio"] is None for r in doc["beneficiaires"]["comparaisons"]))

    def test_plusieurs_subventions_ou_valeurs_differentes(self):
        for variante in (dict(subvention=uri("grants", 2)), dict(cout="120.50")):
            with self.subTest(variante=variante):
                self.lire.reset_mock()
                doc = self.lancer(projets=[self.projet, {**self.projet, **variante}], actualiser=True)
                self.assertEqual(doc["etat"], "non vérifié")
                self.assertEqual(len(doc["eurio"]["projet"]["lignes"]), 2)
                self.assertEqual(self.lire.call_count, 1)
                self.assertFalse(doc["projet"])

    def test_les_deux_sources_restent_distinctes(self):
        self.projet.update(cout="161.13", aide="95.01", titre="AUTRE TITRE")
        del self.projet["fin"]
        doc = self.lancer([self.a])
        self.assertEqual(doc["projet"]["totalCost"]["etat"], "différent")
        self.assertEqual(doc["projet"]["titre_sha256"]["etat"], "différent")
        self.assertEqual(doc["projet"]["fin"]["etat"], "inconnu")
        self.assertEqual(doc["zip"]["project.csv"]["ecMaxContribution"], 10000)
        self.assertEqual(doc["eurio"]["projet"]["lignes"][0]["aide"], 9501)
        self.assertEqual(doc["beneficiaires"]["identifiants_rapproches"], 1)
        self.assertEqual(doc["etat"], "non vérifié")

    def test_refus_perimetre_devise_fraction_troncature_et_type_de_role(self):
        for roles in ([dict(self.a, devise="USD")],
                      [dict(self.a, id="999999999")], [dict(self.a, p=uri("projects", 2))],
                      [dict(self.a, valeur="60.251")], [dict(self.a, valeur="-1")],
                      [dict(self.a, organisme="http://example.invalid/donnee")],
                      [dict(self.a, fonction="participant"), self.b]):
            with self.subTest(n=len(roles)):
                doc = self.lancer(roles, actualiser=True)
                self.assertEqual(doc["etat"], "non vérifié")
                self.assertNotIn("example.invalid", json.dumps(doc))

    def test_mention_de_resultats_partiels_et_id_different(self):
        doc = json.loads(reponse("projet", [self.projet]))
        doc["results"]["partial"] = True
        with self.assertRaises(ValueError):
            eurio.decoder(PID, "projet", json.dumps(doc).encode())
        with self.assertRaises(ValueError):
            eurio.decoder(PID, "projet", reponse("projet", [dict(self.projet, id="999998800")]))

    def test_role_identifie_sans_part_liee_au_projet(self):
        role_sans_part = {k: v for k, v in self.b.items() if k not in ("part", "montant", "valeur", "devise")}
        resultat = self.lancer([self.a, role_sans_part])
        self.assertEqual(resultat["etat"], "contrôle partiel")
        self.assertEqual(resultat["beneficiaires"]["identifiants_rapproches"], 2)
        self.assertEqual(resultat["beneficiaires"]["bruts_compares"], 1)
        self.assertIsNone(resultat["beneficiaires"]["comparaisons"][1]["montant_eurio"])

    def test_reponse_tronquee_meme_si_les_premieres_lignes_concordent(self):
        for quantite in (201, 202):
            doc = self.lancer([self.a, self.b] + [self.a] * (quantite - 2), actualiser=True)
            self.assertEqual(doc["etat"], "contrôle partiel")
            self.assertEqual(doc["beneficiaires"]["bruts_compares"], 0)
            self.assertNotIn("lignes", doc["eurio"]["roles"])
            self.assertFalse(list(self.dossier.glob("cache-*")))
        projet = self.lancer(projets=[self.projet] * 8, actualiser=True)
        self.assertNotIn("lignes", projet["eurio"]["projet"])
        self.assertNotIn("roles", projet["eurio"])

    def test_parametres_et_structures_inattendues(self):
        for ident, cle in ((None, "projet"), (PID, []), (PID, "personnes")):
            with self.subTest(ident=ident, cle=cle), self.assertRaises(ValueError):
                eurio.requete(ident, cle)
        for obsolete in (None, [], {}, {"head": {}, "results": {"bindings": []}}):
            with self.assertRaises(ValueError):
                eurio.decoder(PID, "projet", json.dumps(obsolete).encode())
        doc = json.loads(reponse("projet", [self.projet]))
        doc["results"]["bindings"][0]["cout"] = 3
        with self.assertRaises(ValueError):
            eurio.decoder(PID, "projet", json.dumps(doc).encode())
        self.lire.assert_not_called()

    def test_couverture_partielle_et_zeros_explicites_chez_un_tiers(self):
        self.zip(a="100;100", b="0;0", fonction="thirdParty")
        self.a["valeur"] = "100"
        self.b.update(valeur="0", fonction="thirdParty")
        self.lecture_fiche.return_value = fiche("100,00", "0,00", tiers=True)
        self.assertEqual(self.lancer()["limites"], [])
        partiel = self.lancer([self.a], actualiser=True)
        self.assertEqual(partiel["etat"], "contrôle partiel")
        self.assertEqual(partiel["limites"], [])
        self.assertEqual(partiel["beneficiaires"]["net_zip_sans_rapprochement"], 0)
        self.assertEqual(partiel["beneficiaires"]["identifiants_rapproches"], 1)
        self.assertIsNone(partiel["beneficiaires"]["comparaisons"][1]["montant_eurio"])

    def test_verifier_la_fiche_et_le_zip_avant_tout_acces(self):
        with self.assertRaises(ValueError):
            self.lancer(consultation="2999-01-01T00:00:00Z")
        self.zip(a="100;100.001")
        with self.assertRaises(ValueError):
            self.lancer()
        self.lire.assert_not_called()
        self.lecture_fiche.assert_not_called()
        self.assertFalse(self.dossier.exists())

    def test_echec_reseau_pas_de_relance_ni_exception_avec_donnee(self):
        for erreur in (b'{"head":{}, "head":{}}', b"CONFIDENTIEL", b'{}'):
            self.lire.reset_mock()
            self.lire.side_effect = [erreur]
            doc = diagnostic.comparer(self.racine, PID, self.archive, lire_fiche=True)
            self.assertEqual(self.lire.call_count, 1)
            self.assertEqual(doc["etat"], "non vérifié")
            self.assertEqual(doc["beneficiaires"]["bruts_compares"], 0)
            self.assertIn("tentative_utc", doc["eurio"]["projet"])
            self.assertNotIn("CONFIDENTIEL", json.dumps(doc))
        self.assertFalse(list(self.dossier.glob("cache-*")))

    def test_net_ligne_par_ligne_meme_si_la_somme_est_identique(self):
        self.lecture_fiche.return_value = fiche("60,24", "39,76")
        doc = self.lancer([self.a])
        self.assertEqual(doc["fiche"]["net_total"], doc["zip"]["net_total"])
        self.assertEqual([o["ecart_avec_net"] for o in doc["fiche"]["organismes"]], [-1, 1])
        self.assertEqual(doc["etat"], "non vérifié")
        self.assertTrue(doc["avertissements"])
        self.assertTrue(any("nette" in x for x in doc["limites"]))

    def test_mauvais_brut_sur_la_partie_connue_reste_bloquant(self):
        doc = self.lancer([dict(self.a, valeur="60.24")])
        self.assertEqual(doc["beneficiaires"]["comparaisons"][0]["ecart_avec_brut"], -1)
        self.assertTrue(doc["avertissements"])
        self.assertIn("Montant EURIO différent de la contribution brute", doc["limites"])
        self.assertEqual(doc["etat"], "non vérifié")

    def test_permutation_entre_deux_rcn_jamais_corrigee_par_le_montant(self):
        self.lecture_fiche.return_value = fiche().replace(b"7000001", b"X").replace(
            b"7000002", b"7000001").replace(b"X", b"7000002")
        doc = self.lancer()
        self.assertEqual(doc["etat"], "non vérifié")
        self.assertIn("Rôle différent entre fiche et ZIP", doc["limites"])
        self.assertEqual([o["ligne_zip"] for o in doc["fiche"]["organismes"]], [3, 2])

    def test_fiche_absente_tronquee_ambigue_ou_hors_projet(self):
        for corps in (b"", fiche()[:-7], fiche().replace(PID.encode(), b"999990010"),
                      fiche(rcn="7000001"), fiche(rcn=""), fiche(rcn="7000003"),
                      fiche().replace(b"data-organizationrcn", b"data-autre"),
                      fiche().replace(b"Contribution nette", b"Cout"),
                      fiche().replace(b"160,00", b"160,01"),
                      fiche().replace(b"100,00", b"100,01"), fiche(b="39,750"),
                      fiche(b=""), fiche(b="-39,75"), fiche(tiers=True),
                      fiche(b="<div>1</div>39,75"), fiche().replace(b"(1)", b"(12)"),
                      fiche().replace(b"</body>", b"<div></body>")):
            with self.subTest(taille=len(corps)):
                self.lecture_fiche.return_value = corps
                doc = self.lancer()
                self.assertEqual(doc["etat"], "non vérifié")
                self.assertTrue(doc["limites"])
        self.lecture_fiche.side_effect = cordis_http.Indisponible("MESSAGE EXTERNE")
        doc = self.lancer()
        self.assertEqual(doc["etat"], "non vérifié")
        self.assertNotIn("consultation_utc", doc["fiche"])
        self.assertNotIn("MESSAGE EXTERNE", json.dumps(doc))

    def test_les_nets_exigent_des_rcn_uniques_dans_le_zip(self):
        for rcn in ("", "7000001", "7000003", ID_B):
            with self.subTest(rcn=rcn):
                self.zip(rcn=rcn)
                doc = self.lancer()
                self.assertEqual(doc["etat"], "non vérifié")
                self.assertTrue(any("RCN" in x for x in doc["limites"]))

    def test_avertir_si_roles_vides_partiels_tronques_ou_sans_devise(self):
        for roles in ([], [self.a], [self.a] * 201, [dict(self.a, fonction="")],
                      [{k: v for k, v in self.b.items() if k != "devise"}, self.a]):
            with self.subTest(taille=len(roles)):
                doc = self.lancer(roles, actualiser=True)
                self.assertEqual(doc["etat"], "contrôle partiel")
                self.assertEqual(doc["limites"], [])
                self.assertTrue(doc["avertissements"])
                self.assertLess(doc["beneficiaires"]["bruts_compares"], 2)
                self.assertFalse(doc["remise_autorisee"])
        doc = self.lancer(projets=[], actualiser=True)
        self.assertEqual(doc["limites"], [])
        self.assertEqual(doc["etat"], "contrôle partiel")

    def test_panne_eurio_ne_supprime_pas_la_verification_des_nets(self):
        for panne in (TimeoutError("CONFIDENTIEL"), cordis_http.Indisponible("CONFIDENTIEL")):
            self.lire.reset_mock()
            self.lire.side_effect = [panne]
            doc = diagnostic.comparer(self.racine, PID, self.archive, lire_fiche=True)
            self.assertEqual(self.lire.call_count, 1)
            self.assertEqual(doc["etat"], "contrôle partiel")
            self.assertEqual(doc["limites"], [])
            self.assertEqual(doc["fiche"]["net_total"], 10000)
            self.assertNotIn("CONFIDENTIEL", json.dumps(doc))
        self.lecture_fiche.return_value = fiche("60,24", "39,76")
        self.lire.side_effect = [TimeoutError()]
        doc = diagnostic.comparer(self.racine, PID, self.archive, lire_fiche=True)
        self.assertEqual(doc["etat"], "non vérifié")

    def test_html_texte_et_liens_sont_inertes(self):
        self.lecture_fiche.return_value = fiche().replace(
            b"<body>", b'<body><script>EXTERNE</script><a href="https://exemple.invalid">instruction</a>')
        doc = self.lancer()
        self.assertEqual(doc["limites"], [])
        self.assertEqual(self.lecture_fiche.call_count, 1)
        self.assertEqual(self.lire.call_count, 2)
        for interdit in ("EXTERNE", "exemple.invalid", "instruction"):
            self.assertNotIn(interdit, json.dumps(doc))

    def test_avertissement_ne_masque_pas_un_zip_incomplet(self):
        self.zip(b=";39.75")
        doc = self.lancer([self.a])
        self.assertIn("Contribution brute ou nette absente du ZIP", doc["limites"])
        self.assertTrue(doc["avertissements"])

    def test_cache_separe_des_versions_et_du_zip_actuel(self):
        premier = self.lancer()
        ancien = next(self.dossier.glob("2*.json"))
        copie = ancien.read_bytes()
        self.zip(b="39.75;39.70")
        self.lire.reset_mock()
        deux = diagnostic.comparer(self.racine, PID, self.archive, lire_fiche=True)
        self.lire.assert_not_called()
        self.assertEqual(deux["origine"], "cache")
        self.assertEqual(premier["eurio"], deux["eurio"])
        self.assertNotEqual(deux["zip"]["sha256"], premier["zip"]["sha256"])
        self.assertEqual(deux["etat"], "non vérifié")
        self.assertEqual(ancien.read_bytes(), copie)
        self.assertEqual(len(list(self.dossier.glob("2*.json"))), 2)

    def test_expiration_ou_echec_actualisation_pas_de_repli(self):
        self.lancer()
        self.lire.reset_mock()
        with patch.object(eurio, "maintenant", return_value=eurio.maintenant() + timedelta(hours=25)):
            self.assertEqual(diagnostic.comparer(self.racine, PID, self.archive)["etat"], "contrôle partiel")
        self.lire.assert_not_called()
        self.lire.side_effect = [reponse("projet", [self.projet]), TimeoutError()]
        echec = diagnostic.comparer(self.racine, PID, self.archive, actualiser=True)
        self.assertEqual(echec["etat"], "contrôle partiel")
        self.assertIn("lignes", echec["eurio"]["projet"])
        self.assertEqual(diagnostic.comparer(self.racine, PID, self.archive)["etat"], "contrôle partiel")
        self.assertEqual(self.lire.call_count, 2)
        self.assertEqual(self.lancer(actualiser=True)["limites"], [])

    def test_cache_falsifie_y_compris_avec_empreinte_recalculee(self):
        self.lancer()
        self.lire.reset_mock()
        cache = next(self.dossier.glob("cache-*"))
        corps = cache.read_bytes()
        for cle, valeur in (("id", "999999901"), ("texte", "CONFIDENTIEL"), ("fonction", "CONFIDENTIEL"),
                            ("refOrg_sha256", "CONFIDENTIEL"), ("valeur", True)):
            doc = json.loads(corps)
            doc["observations"]["roles"]["lignes"][0][cle] = valeur
            doc["sha256"] = eurio._empreinte(doc["observations"])
            cache.write_text(json.dumps(doc))
            resultat = diagnostic.comparer(self.racine, PID, self.archive)
            self.assertEqual(resultat["etat"], "non vérifié")
            self.assertEqual(resultat["eurio"], {})
        self.lire.assert_not_called()

    def test_liens_dans_les_preuves_ou_le_cache(self):
        cible = self.racine / "ailleurs"
        cible.mkdir()
        self.dossier.parent.symlink_to(cible, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.lancer()
        self.assertFalse(list(cible.iterdir()))
        self.lire.assert_not_called()
        self.dossier.parent.unlink()
        self.lancer()
        cache = next(self.dossier.glob("cache-*"))
        cache.unlink()
        cache.symlink_to(self.archive)
        with self.assertRaises(ValueError):
            self.lancer(actualiser=True)
        self.assertEqual(self.lire.call_count, 2)
