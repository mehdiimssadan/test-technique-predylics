import logging
from .agent import comprendre_gemini, repondre
from .commandes import message_deja_traite
from .vocal import transcrire_gemini

NON_COMPRIS = "Je n'ai pas pu comprendre ce message. Pouvez-vous l'écrire ou refaire un vocal ?"
TYPE_INCONNU = "Je comprends seulement les messages écrits et les notes vocales."

def traiter(msg, wa, db, catalogue, comprendre=comprendre_gemini, transcrire=transcrire_gemini):
    """Traite un message WhatsApp reçu et envoie la réponse. Retourne le texte envoyé, ou None."""
    if message_deja_traite(db, msg["id"]):
        return None
    client, genre = msg["from"], msg.get("type")
    if genre == "text":
        texte = msg["text"]["body"]
    elif genre == "audio":
        try:
            audio = wa.download(msg["audio"]["id"])
            texte = transcrire(audio, msg["audio"].get("mime_type", "audio/ogg"))
        except Exception as e:
            logging.error("Vocal illisible : %r", e)
            texte = ""
        if not texte:
            return _envoyer(wa, client, NON_COMPRIS)
    else:
        return _envoyer(wa, client, TYPE_INCONNU)
    return _envoyer(wa, client, repondre(db, catalogue, client, texte, comprendre))

def _envoyer(wa, client, texte):
    try:
        wa.send_text(client, texte)
    except Exception as e:
        logging.error("Réponse non envoyée : %r", e)
    return texte