import logging, os, re
from typing import Optional
from pydantic import BaseModel
from .commandes import annuler, creer_devis, valider

class LigneDemandee(BaseModel):
    ref: str                      # STD, HYD, MINI, ou AMBIGU si le produit n'est pas clair
    quantite: Optional[int] = None
    surface_m2: Optional[float] = None

class Intention(BaseModel):
    action: str                   # devis | valider | annuler | question | autre
    lignes: list[LigneDemandee] = []
    numero_devis: Optional[int] = None
    reponse: Optional[str] = None  # question de clarification, sans aucun prix

MOT_DE_VALIDATION = re.compile(r"\b(valide|valider|confirme|confirmer|oui)\b", re.IGNORECASE)
SOUCI = "Je n'ai pas bien compris. Pouvez-vous reformuler votre demande ?"

def _consigne(catalogue):
    produits = "\n".join(f"- {p.ref} : {p.nom}, {p.surface_m2} m² par plaque" for p in catalogue.values())
    return (
        "Tu aides à prendre des commandes de plaques pour l'entreprise PIOLET. Tu ne fais que COMPRENDRE le message.\n"
        f"Produits :\n{produits}\n"
        "Règles :\n"
        "- action = devis (nouvelle demande ou modification), valider, annuler, question ou autre.\n"
        "- ref = la référence du produit. Si le produit n'est pas clair (par exemple « hydrofuge » sans préciser "
        "grand format ou compacte), mets ref = AMBIGU et action = question avec une courte question dans reponse.\n"
        "- Mets quantite pour un nombre de plaques et surface_m2 pour des mètres carrés. Convertis les nombres écrits en lettres.\n"
        "- action = valider seulement si le client dit clairement qu'il valide ou confirme. Mets numero_devis s'il le cite.\n"
        "- N'écris jamais de prix, de total ni de stock. Ne calcule rien.\n"
        "- Si le message modifie la commande, reprends toutes les lignes voulues."
    )

def comprendre_gemini(texte, contexte, catalogue):
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    reponse = client.models.generate_content(
        model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash"),
        contents=f"{contexte}\n\nMessage du client : {texte}",
        config=types.GenerateContentConfig(system_instruction=_consigne(catalogue),
                                           response_mime_type="application/json",
                                           response_schema=Intention, temperature=0))
    return reponse.parsed or Intention(action="autre")

def _init(db):
    db.execute("CREATE TABLE IF NOT EXISTS historique(id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, role TEXT, texte TEXT)")

def _noter(db, phone, role, texte):
    db.execute("INSERT INTO historique(phone, role, texte) VALUES (?,?,?)", (phone, role, texte))

def _contexte(db, phone):
    echanges = db.execute("SELECT role, texte FROM historique WHERE phone=? ORDER BY id DESC LIMIT 6", (phone,)).fetchall()[::-1]
    actif = db.execute("SELECT num FROM devis WHERE phone=? AND statut='actif'", (phone,)).fetchone()
    entete = f"Devis actif du client : devis {actif[0]}." if actif else "Le client n'a pas de devis actif."
    return entete + "\nÉchanges récents :\n" + "\n".join(f"{r} : {t}" for r, t in echanges)

def repondre(db, catalogue, phone, texte, comprendre=comprendre_gemini):
    """Le modèle propose une intention ; le code vérifie et exécute."""
    _init(db)
    contexte = _contexte(db, phone)
    _noter(db, phone, "client", texte)
    try:
        intention = comprendre(texte, contexte, catalogue)
    except Exception as e:
        logging.error("Erreur du modèle : %r", e)
        return _noter_reponse(db, phone, SOUCI)
    if intention.action == "devis":
        if any(l.ref.upper() == "AMBIGU" for l in intention.lignes):
            return _noter_reponse(db, phone, _question(intention, catalogue))
        demandes = [{"ref": l.ref, "quantite": l.quantite, "surface_m2": l.surface_m2} for l in intention.lignes]
        texte_rep = creer_devis(db, catalogue, phone, demandes)
    elif intention.action == "valider":
        if not MOT_DE_VALIDATION.search(texte):
            num = intention.numero_devis or "en cours"
            texte_rep = f"Pour confirmer, écrivez ou dites « Je valide le devis {num} »."
        else:
            texte_rep = valider(db, phone, intention.numero_devis)
    elif intention.action == "annuler":
        texte_rep = annuler(db, phone)
    elif intention.action == "question":
        texte_rep = _question(intention, catalogue)
    else:
        texte_rep = "Bonjour ! Dites-moi quelles plaques et quelle quantité (ou surface) il vous faut."
    return _noter_reponse(db, phone, texte_rep)

def _question(intention, catalogue):
    r = intention.reponse
    if r and "€" not in r and len(r) < 300:
        return r
    choix = " ; ".join(f"{p.ref} ({p.nom})" for p in catalogue.values())
    return f"Quel produit souhaitez-vous exactement ? Choix : {choix}."

def _noter_reponse(db, phone, texte):
    _noter(db, phone, "assistant", texte)
    return texte