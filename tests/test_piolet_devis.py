import pytest
from piolet.devis import charger_catalogue, construire_ligne, euros, plaques_pour_surface

C = charger_catalogue()

def test_7m2_standard_donne_3_plaques():
    ligne, err = construire_ligne(C, "STD", surface_m2=7)
    assert err is None and ligne.quantite == 3 and ligne.total_centimes == 2760

@pytest.mark.parametrize("surface,attendu", [(3, 1), ("3.01", 2), (9, 3), (0.5, 1)])
def test_arrondi_au_dessus(surface, attendu):
    assert plaques_pour_surface(surface, C["STD"]) == attendu

def test_mini_compacte_utilise_1_5_m2():
    assert plaques_pour_surface(6, C["MINI"]) == 4

def test_exemple_du_sujet_5_hyd():
    ligne, err = construire_ligne(C, "HYD", quantite=5)
    assert ligne.total_centimes == 7400 and euros(ligne.total_centimes) == "74,00 €"

def test_stock_insuffisant():
    ligne, err = construire_ligne(C, "HYD", quantite=13)
    assert ligne is None and "12 disponible" in err

@pytest.mark.parametrize("args", [dict(quantite=0), dict(quantite=-2), dict(quantite=1.5), dict(surface_m2=0), dict(), dict(quantite=1, surface_m2=3)])
def test_demandes_invalides(args):
    ligne, err = construire_ligne(C, "STD", **args)
    assert ligne is None and err

def test_reference_inconnue_et_minuscules():
    assert construire_ligne(C, "XXX", quantite=1)[0] is None
    assert construire_ligne(C, "std", quantite=1)[0] is not None

def test_euros():
    assert euros(2760) == "27,60 €" and euros(123456) == "1 234,56 €"