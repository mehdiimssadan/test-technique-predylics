import pytest
from piolet.agent import Intention, LigneDemandee as L, repondre
from piolet.commandes import ouvrir
from piolet.devis import charger_catalogue

C = charger_catalogue()

@pytest.fixture
def db():
    return ouvrir(":memory:", C)

def faux(*intentions):
    """Faux modèle : renvoie les intentions dans l'ordre et garde les contextes reçus."""
    file, vus = list(intentions), []
    def comprendre(texte, contexte, catalogue):
        vus.append(contexte)
        r = file.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    comprendre.vus = vus
    return comprendre

def nb_devis(db):
    return db.execute("SELECT COUNT(*) FROM devis").fetchone()[0]

def test_parcours_complet_du_sujet(db):
    m = faux(Intention(action="devis", lignes=[L(ref="STD", surface_m2=7)]),
             Intention(action="devis", lignes=[L(ref="HYD", quantite=5)]),
             Intention(action="valider", numero_devis=2))
    assert "Total à payer 27,60 €" in repondre(db, C, "A", "sept m2 de plaques standard", m)
    r2 = repondre(db, C, "A", "Non, finalement cinq plaques hydrofuges grand format", m)
    assert r2.startswith("Devis 2 • Remplace le devis 1.") and "74,00 €" in r2
    assert repondre(db, C, "A", "Je valide le devis 2", m) == "Votre commande est confirmée !"

def test_produit_ambigu_pose_une_question_sans_creer_de_devis(db):
    m = faux(Intention(action="question", lignes=[L(ref="AMBIGU", quantite=5)],
                       reponse="Grand format (HYD) ou compacte (MINI) ?"))
    assert repondre(db, C, "A", "cinq plaques hydrofuges", m) == "Grand format (HYD) ou compacte (MINI) ?"
    assert nb_devis(db) == 0

def test_ambigu_meme_si_le_modele_dit_devis(db):
    m = faux(Intention(action="devis", lignes=[L(ref="AMBIGU", quantite=5)]))
    assert "Quel produit" in repondre(db, C, "A", "cinq plaques hydrofuges", m) and nb_devis(db) == 0

def test_validation_sans_mot_explicite_ne_reserve_rien(db):
    repondre(db, C, "A", "x", faux(Intention(action="devis", lignes=[L(ref="HYD", quantite=5)])))
    r = repondre(db, C, "A", "le devis 1 me va bien", faux(Intention(action="valider", numero_devis=1)))
    assert "Je valide le devis 1" in r
    assert db.execute("SELECT quantite FROM stock WHERE ref='HYD'").fetchone()[0] == 12

def test_le_modele_ne_peut_pas_annoncer_un_prix(db):
    m = faux(Intention(action="question", reponse="Ce sera 12 € la plaque, laquelle ?"))
    assert "12 €" not in repondre(db, C, "A", "bonjour", m)

def test_reference_inventee_par_le_modele(db):
    m = faux(Intention(action="devis", lignes=[L(ref="ZZZ", quantite=2)]))
    assert "Référence inconnue" in repondre(db, C, "A", "des plaques magiques", m) and nb_devis(db) == 0

def test_panne_du_modele(db):
    r = repondre(db, C, "A", "salut", faux(RuntimeError("API indisponible")))
    assert "reformuler" in r

def test_annulation(db):
    repondre(db, C, "A", "x", faux(Intention(action="devis", lignes=[L(ref="STD", quantite=1)])))
    assert repondre(db, C, "A", "Annuler", faux(Intention(action="annuler"))) == "Votre devis est annulé."

def test_le_modele_recoit_l_historique(db):
    m = faux(Intention(action="question", reponse="Grand format ou compacte ?"), Intention(action="autre"))
    repondre(db, C, "A", "cinq plaques hydrofuges", m)
    repondre(db, C, "A", "grand format", m)
    assert "cinq plaques hydrofuges" in m.vus[1] and "Grand format ou compacte" in m.vus[1]

def test_historiques_separes_par_client(db):
    m = faux(Intention(action="autre"), Intention(action="autre"))
    repondre(db, C, "A", "secret de A", m)
    repondre(db, C, "B", "bonjour", m)
    assert "secret de A" not in m.vus[1]