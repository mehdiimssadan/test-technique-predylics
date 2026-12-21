import json, sqlite3
from dataclasses import replace
from .devis import construire_ligne, euros

def ouvrir(chemin, catalogue):
    db = sqlite3.connect(chemin, isolation_level=None)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS stock(ref TEXT PRIMARY KEY, quantite INTEGER NOT NULL CHECK(quantite >= 0));
        CREATE TABLE IF NOT EXISTS devis(phone TEXT, num INTEGER, statut TEXT, lignes TEXT, total INTEGER,
                                         PRIMARY KEY(phone, num));
        CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY);""")
    for p in catalogue.values():
        db.execute("INSERT OR IGNORE INTO stock VALUES (?, ?)", (p.ref, p.stock))
    return db

def message_deja_traite(db, message_id):
    return db.execute("INSERT OR IGNORE INTO messages VALUES (?)", (message_id,)).rowcount == 0

def catalogue_vivant(db, catalogue):
    stock = dict(db.execute("SELECT ref, quantite FROM stock"))
    return {r: replace(p, stock=stock.get(r, 0)) for r, p in catalogue.items()}

def _texte_devis(num, remplace, lignes, total):
    intro = f"Devis {num}" + (f" • Remplace le devis {remplace}." if remplace else " •")
    detail = " ".join(f"{l['nom']} ({l['ref']}), {l['quantite']} pièce(s) à {euros(l['prix'])} chacune." for l in lignes)
    return (f"{intro} {detail} Total à payer {euros(total)}. "
            f"Pour commander, écrivez ou dites « Je valide le devis {num} ». "
            "Vous pouvez aussi modifier la demande ou répondre « Annuler ».")

def creer_devis(db, catalogue, phone, demandes):
    """demandes : [{'ref': 'HYD', 'quantite': 5}] ou [{'ref': 'STD', 'surface_m2': 7}]. Retourne le texte à envoyer."""
    if not demandes:
        return "Quels produits souhaitez-vous commander ?"
    vivant = catalogue_vivant(db, catalogue)
    lignes = []
    for d in demandes:
        ligne, erreur = construire_ligne(vivant, d["ref"], d.get("quantite"), d.get("surface_m2"))
        if erreur:
            return erreur + " Votre devis précédent, s'il y en a un, reste valable."
        lignes.append({"ref": ligne.produit.ref, "nom": ligne.produit.nom, "quantite": ligne.quantite,
                       "prix": ligne.produit.prix_centimes})
    total = sum(l["quantite"] * l["prix"] for l in lignes)
    db.execute("BEGIN IMMEDIATE")
    try:
        actif = db.execute("SELECT num FROM devis WHERE phone=? AND statut='actif'", (phone,)).fetchone()
        num = (db.execute("SELECT MAX(num) FROM devis WHERE phone=?", (phone,)).fetchone()[0] or 0) + 1
        db.execute("UPDATE devis SET statut='remplace' WHERE phone=? AND statut='actif'", (phone,))
        db.execute("INSERT INTO devis VALUES (?, ?, 'actif', ?, ?)", (phone, num, json.dumps(lignes), total))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return _texte_devis(num, actif[0] if actif else None, lignes, total)

def valider(db, phone, num=None):
    db.execute("BEGIN IMMEDIATE")
    try:
        if num is None:
            ligne = db.execute("SELECT num FROM devis WHERE phone=? AND statut='actif'", (phone,)).fetchone()
            num = ligne[0] if ligne else None
        row = db.execute("SELECT statut, lignes FROM devis WHERE phone=? AND num=?", (phone, num)).fetchone()
        if row is None:
            return _fin(db, "Je ne trouve pas ce devis. Envoyez-moi votre demande et je vous en prépare un.")
        statut, lignes = row[0], json.loads(row[1])
        if statut == "confirme":
            return _fin(db, f"Votre commande du devis {num} est déjà confirmée.")
        if statut != "actif":
            actif = db.execute("SELECT num FROM devis WHERE phone=? AND statut='actif'", (phone,)).fetchone()
            suite = f" Le devis valable est le devis {actif[0]}." if actif else " Envoyez-moi une nouvelle demande."
            return _fin(db, f"Le devis {num} n'est plus valable.{suite}")
        for l in lignes:
            dispo = db.execute("SELECT quantite FROM stock WHERE ref=?", (l["ref"],)).fetchone()[0]
            if dispo < l["quantite"]:
                return _fin(db, f"Stock insuffisant pour {l['ref']} : {dispo} disponible(s). Aucune réservation faite. "
                                "Vous pouvez modifier la demande.")
        for l in lignes:
            db.execute("UPDATE stock SET quantite = quantite - ? WHERE ref=?", (l["quantite"], l["ref"]))
        db.execute("UPDATE devis SET statut='confirme' WHERE phone=? AND num=?", (phone, num))
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise
    return "Votre commande est confirmée !"

def _fin(db, texte):
    db.execute("ROLLBACK")
    return texte

def annuler(db, phone):
    n = db.execute("UPDATE devis SET statut='annule' WHERE phone=? AND statut='actif'", (phone,)).rowcount
    return "Votre devis est annulé." if n else "Vous n'avez aucun devis en cours."