import pytest
from piolet.commandes import annuler, creer_devis, message_deja_traite, ouvrir, valider
from piolet.devis import charger_catalogue

C = charger_catalogue()

@pytest.fixture
def db():
    return ouvrir(":memory:", C)

def stock(db, ref):
    return db.execute("SELECT quantite FROM stock WHERE ref=?", (ref,)).fetchone()[0]

def test_parcours_du_sujet(db):
    assert "Total à payer 27,60 €" in creer_devis(db, C, "A", [{"ref": "STD", "surface_m2": 7}])
    devis2 = creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 5}])
    assert devis2.startswith("Devis 2 • Remplace le devis 1.")
    assert "Total à payer 74,00 €" in devis2 and "Je valide le devis 2" in devis2
    assert valider(db, "A", 2) == "Votre commande est confirmée !"
    assert stock(db, "HYD") == 7 and stock(db, "STD") == 40

def test_devis_remplace_ne_reserve_rien(db):
    creer_devis(db, C, "A", [{"ref": "STD", "quantite": 2}])
    creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 5}])
    assert "plus valable" in valider(db, "A", 1) and "devis 2" in valider(db, "A", 1)
    assert stock(db, "STD") == 40

def test_double_validation_reserve_une_seule_fois(db):
    creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 5}])
    valider(db, "A", 1)
    assert "déjà confirmée" in valider(db, "A", 1)
    assert stock(db, "HYD") == 7

def test_annulation(db):
    creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 5}])
    assert annuler(db, "A") == "Votre devis est annulé."
    assert "plus valable" in valider(db, "A", 1) and stock(db, "HYD") == 12

def test_dernier_stock_pris_par_un_autre_client(db):
    creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 12}])
    creer_devis(db, C, "B", [{"ref": "HYD", "quantite": 12}])
    assert valider(db, "A", 1) == "Votre commande est confirmée !"
    assert "Stock insuffisant" in valider(db, "B", 1) and stock(db, "HYD") == 0

def test_modification_impossible_garde_l_ancien_devis(db):
    creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 5}])
    assert "Stock insuffisant" in creer_devis(db, C, "A", [{"ref": "HYD", "quantite": 99}])
    assert valider(db, "A", 1) == "Votre commande est confirmée !"

def test_devis_de_deux_clients_separes(db):
    creer_devis(db, C, "A", [{"ref": "STD", "quantite": 1}])
    creer_devis(db, C, "B", [{"ref": "STD", "quantite": 1}])
    assert "Je ne trouve pas" in valider(db, "A", 2)

def test_valider_sans_numero_prend_le_devis_actif(db):
    creer_devis(db, C, "A", [{"ref": "MINI", "quantite": 2}])
    assert valider(db, "A") == "Votre commande est confirmée !"

def test_commande_multi_lignes_tout_ou_rien(db):
    creer_devis(db, C, "A", [{"ref": "STD", "quantite": 2}, {"ref": "HYD", "quantite": 12}])
    creer_devis(db, C, "B", [{"ref": "HYD", "quantite": 1}])
    valider(db, "B", 1)
    assert "Stock insuffisant" in valider(db, "A", 1) and stock(db, "STD") == 40

def test_message_deja_traite(db):
    assert message_deja_traite(db, "m1") is False and message_deja_traite(db, "m1") is True