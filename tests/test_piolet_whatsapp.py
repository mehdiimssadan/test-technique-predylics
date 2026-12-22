import hashlib, hmac, json
import pytest
from fastapi.testclient import TestClient
from piolet import app as appli
from piolet.agent import Intention, LigneDemandee as L
from piolet.commandes import ouvrir
from piolet.devis import charger_catalogue
from piolet.traitement import NON_COMPRIS, TYPE_INCONNU, traiter

C = charger_catalogue()

class FauxWA:
    def __init__(self, audio=b"voix"): self.envoyes, self.audio = [], audio
    def send_text(self, to, texte): self.envoyes.append((to, texte))
    def download(self, media_id):
        if self.audio is None: raise RuntimeError("téléchargement impossible")
        return self.audio

def texte(i, contenu, de="212600000001"):
    return {"id": i, "from": de, "type": "text", "text": {"body": contenu}}

def vocal(i, de="212600000001"):
    return {"id": i, "from": de, "type": "audio", "audio": {"id": "a1", "mime_type": "audio/ogg; codecs=opus"}}

def modele(*intentions):
    file = list(intentions)
    return lambda t, c, cat: file.pop(0)

@pytest.fixture
def db():
    return ouvrir(":memory:", C)

def test_texte_recu_reponse_envoyee_au_bon_numero(db):
    wa = FauxWA()
    m = modele(Intention(action="devis", lignes=[L(ref="HYD", quantite=5)]))
    traiter(texte("m1", "cinq plaques hydrofuges grand format"), wa, db, C, m)
    assert wa.envoyes[0][0] == "212600000001" and "74,00 €" in wa.envoyes[0][1]

def test_meme_message_recu_deux_fois_une_seule_reponse(db):
    wa, m = FauxWA(), modele(Intention(action="devis", lignes=[L(ref="STD", quantite=1)]))
    traiter(texte("m1", "une plaque"), wa, db, C, m)
    assert traiter(texte("m1", "une plaque"), wa, db, C, m) is None
    assert len(wa.envoyes) == 1

def test_vocal_transcrit_puis_compris(db):
    wa, vus = FauxWA(b"octets"), []
    def transcrire(audio, mime):
        vus.append((audio, mime)); return "sept mètres carrés de plaques standard"
    traiter(vocal("v1"), wa, db, C, modele(Intention(action="devis", lignes=[L(ref="STD", surface_m2=7)])), transcrire)
    assert vus == [(b"octets", "audio/ogg; codecs=opus")] and "27,60 €" in wa.envoyes[0][1]

@pytest.mark.parametrize("audio,transcription", [(None, "x"), (b"voix", "")])
def test_vocal_illisible(db, audio, transcription):
    wa = FauxWA(audio)
    traiter(vocal("v1"), wa, db, C, modele(), lambda a, m: transcription)
    assert wa.envoyes == [("212600000001", NON_COMPRIS)]

def test_type_non_gere(db):
    wa = FauxWA()
    traiter({"id": "i1", "from": "212600000001", "type": "image"}, wa, db, C, modele())
    assert wa.envoyes == [("212600000001", TYPE_INCONNU)]

def test_echec_d_envoi_ne_plante_pas(db):
    class Panne(FauxWA):
        def send_text(self, to, texte): raise RuntimeError("API WhatsApp indisponible")
    traiter(texte("m1", "bonjour"), Panne(), db, C, modele(Intention(action="autre")))

# --- webhook ---
SECRET = "secret-de-test"

def requete(phone_id):
    corps = {"entry": [{"changes": [{"value": {"metadata": {"phone_number_id": phone_id},
             "messages": [texte("w1", "bonjour")]}}]}]}
    brut = json.dumps(corps).encode()
    signature = "sha256=" + hmac.new(SECRET.encode(), brut, hashlib.sha256).hexdigest()
    return brut, signature

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("APP_SECRET", SECRET); monkeypatch.setenv("PHONE_NUMBER_ID", "123"); monkeypatch.setenv("VERIFY_TOKEN", "mdp")
    recus = []
    monkeypatch.setattr(appli, "process", recus.append)
    c = TestClient(appli.app); c.recus = recus
    return c

def test_webhook_verification_meta(client):
    assert client.get("/webhook", params={"hub.verify_token": "mdp", "hub.challenge": "42"}).text == "42"
    assert client.get("/webhook", params={"hub.verify_token": "faux", "hub.challenge": "42"}).status_code == 403

def test_webhook_refuse_signature_invalide(client):
    brut, _ = requete("123")
    assert client.post("/webhook", content=brut, headers={"X-Hub-Signature-256": "sha256=faux"}).status_code == 403
    assert client.recus == []

def test_webhook_accepte_signature_valide(client):
    brut, signature = requete("123")
    assert client.post("/webhook", content=brut, headers={"X-Hub-Signature-256": signature}).status_code == 200
    assert len(client.recus) == 1

def test_webhook_ignore_un_autre_numero(client):
    brut, signature = requete("999")
    client.post("/webhook", content=brut, headers={"X-Hub-Signature-256": signature})
    assert client.recus == []