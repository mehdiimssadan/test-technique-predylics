import hashlib, io, json, re, sqlite3
from pathlib import Path
import httpx
from pypdf import PdfReader

ROOT = Path(__file__).parent

def patient_id(data: bytes, kind: str):
    """Identifiant unique d'un PDF de type 'Bilan' ou 'Ordonnance', sinon None."""
    try:
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return None
    ids = set(re.findall(r"Identifiant patient fictif\s*/\s*(P\d+)\b", text))
    titled = re.search(rf"^\s*{kind}\b", text, re.MULTILINE)
    return ids.pop() if titled and len(ids) == 1 else None

def open_db(path):
    db = sqlite3.connect(path, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY)")
    db.execute("CREATE TABLE IF NOT EXISTS sent(phone TEXT, doc TEXT, PRIMARY KEY(phone, doc))")
    return db

def claim(db, sql, *args):
    return db.execute(sql, args).rowcount == 1

def load_config():
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

def alert(wa, cfg, reason):
    try:
        wa.send_text(cfg["doctor_alert_number"], f"Vérification requise : {reason}")
    except Exception:
        print("Alerte non envoyée :", reason)
    return "blocked"

def handle(msg, wa, db, cfg=None, folder=ROOT / "ordonnances"):
    if not claim(db, "INSERT OR IGNORE INTO messages VALUES (?)", msg["id"]):
        return "duplicate"
    cfg = cfg or load_config()
    phone = msg["from"]
    patient = cfg["patients"].get(phone)
    if not patient:
        return alert(wa, cfg, f"numéro inconnu (…{phone[-4:]})")
    pid = patient["id"]
    if msg.get("type") != "document" or msg["document"].get("mime_type") != "application/pdf":
        return "ignored"
    try:
        bilan = wa.download(msg["document"]["id"])
    except Exception:
        return alert(wa, cfg, f"téléchargement impossible pour {pid}")
    if patient_id(bilan, "Bilan") != pid:
        return alert(wa, cfg, f"bilan illisible ou différent du dossier {pid}")
    name = patient.get("ordonnance")
    if not name or not (folder / name).is_file():
        return alert(wa, cfg, f"aucune ordonnance autorisée pour {pid}")
    data = (folder / name).read_bytes()
    if patient_id(data, "Ordonnance") != pid:
        return alert(wa, cfg, f"l'ordonnance configurée ne correspond pas à {pid}")
    key = (phone, hashlib.sha256(data).hexdigest())
    if not claim(db, "INSERT OR IGNORE INTO sent VALUES (?,?)", *key):
        return "already_sent"
    try:
        wa.send_pdf(phone, data, name)
    except httpx.HTTPStatusError as e:
        if e.response.status_code < 500:   # refus certain : un nouvel essai est permis
            db.execute("DELETE FROM sent WHERE phone=? AND doc=?", key)
        return alert(wa, cfg, f"envoi en échec pour {pid}")
    except Exception:                       # résultat incertain : on ne renvoie pas
        return alert(wa, cfg, f"envoi incertain pour {pid}")
    return "sent"