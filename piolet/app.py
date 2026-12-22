import json, logging, os
from pathlib import Path
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from common.whatsapp import WhatsApp, valid_signature
from .commandes import ouvrir
from .devis import charger_catalogue
from .traitement import traiter

app = FastAPI()
logging.basicConfig(level=logging.INFO)

@app.get("/webhook")
def verify(request: Request):
    q = request.query_params
    token = os.getenv("VERIFY_TOKEN")
    if token and q.get("hub.verify_token") == token:
        return PlainTextResponse(q.get("hub.challenge", ""))
    raise HTTPException(403)

def process(msg):
    catalogue = charger_catalogue()
    db = ouvrir(os.getenv("PIOLET_DB_PATH", str(Path(__file__).parent / "piolet.db")), catalogue)
    try:
        print("Réponse :", traiter(msg, WhatsApp(), db, catalogue))
    finally:
        db.close()

@app.post("/webhook")
async def receive(request: Request, tasks: BackgroundTasks):
    body = await request.body()
    if not valid_signature(body, request.headers.get("X-Hub-Signature-256", ""), os.getenv("APP_SECRET", "")):
        raise HTTPException(403)
    for entry in json.loads(body).get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            if value.get("metadata", {}).get("phone_number_id") != os.getenv("PHONE_NUMBER_ID"):
                continue
            for msg in value.get("messages", []):
                tasks.add_task(process, msg)
    return {"status": "ok"}