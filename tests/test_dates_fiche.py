"""Dates fictives. Aucun appel aux pages de CORDIS."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
import cordis_fiche

PID = "999998341"
SIGNATURE = """<div data-se="project__info-signature"><br/>
<span class="c-project-info__label">Date de signature de la CE</span>
29&nbsp;Février 2024</div>"""
RESILIATION = """<div data-se="project__info-termination">
<span class="c-project-info__label">Date de résiliation</span> 3 août 2025</div>"""
FICHE = f"""<html><link rel="canonical" href="https://cordis.europa.eu/project/id/{PID}/fr">
{SIGNATURE}<div class="c-project-info__overall">€ 50,00</div>
<div class="c-project-info__eu">€ 42,00</div>
<h3>Coordinateur</h3><div class="c-organisation c-part-info">
<div class="c-part-info__subtitle">Contribution nette de l'UE</div>
<div class="c-part-info__content">€ 42,00</div>
<div data-organizationrcn="9999954"></div></div></html>""".encode()


class DatesFiche(unittest.TestCase):
    def test_seules_dates_reconnues(self):
        self.assertEqual(cordis_fiche.dates((SIGNATURE + RESILIATION).encode()),
                         {"signature": "2024-02-29", "resiliation": "2025-08-03"})

    def test_champs_ambigus_ou_absents_restant_inconnus(self):
        for texte in ("", SIGNATURE * 2, SIGNATURE.replace("2024", "2023"),
                      SIGNATURE.replace("signature de la CE", "fin"),
                      SIGNATURE.replace("Février", "<b>Février</b>"),
                      SIGNATURE.replace("data-se", "hidden data-se"),
                      SIGNATURE.replace("29", "29 ou 22"), f"<script>{SIGNATURE}</script>",
                      SIGNATURE.replace("project__info-signature", "project__info-end"),
                      SIGNATURE.replace("29", "Texte libre 29")):
            with self.subTest(texte=texte):
                resultat = cordis_fiche.dates((texte + RESILIATION).encode())
                self.assertEqual(resultat, {"signature": None, "resiliation": "2025-08-03"})

    def test_option_locale_sans_deuxieme_lecture_ni_impact_sur_le_diagnostic(self):
        export = {"project.csv": {"totalCost": 5000, "ecMaxContribution": 4200}, "net_total": 4200,
                  "organization.csv": [{"lignes": [2], "netEcContribution": 4200, "fonction": "coordinator",
                                        "rcn_sha256": cordis_fiche.rcn("9999954")}]}
        for options in ({}, {"calendrier": True}):
            fiche, limites = {}, set()
            with patch.object(cordis_fiche.cordis_http, "lire_fiche", return_value=FICHE) as lire:
                cordis_fiche.controler(PID, fiche, export, limites, **options)
                lire.assert_called_once_with(PID)
            self.assertFalse(limites)
            self.assertEqual(fiche.get("calendrier"),
                             {"signature": "2024-02-29", "resiliation": None} if options else None)
        fiche, limites = {}, set()
        with patch.object(cordis_fiche.cordis_http, "lire_fiche", return_value=FICHE):
            cordis_fiche.controler("999992222", fiche, export, limites, calendrier=True)
        self.assertTrue(limites)
        self.assertNotIn("calendrier", fiche)
