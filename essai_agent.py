import logging

from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)

from piolet.agent import repondre
from piolet.commandes import ouvrir
from piolet.devis import charger_catalogue

C = charger_catalogue()
db = ouvrir(":memory:", C)
print("Écrivez comme un client (Ctrl+C pour quitter)")
while True:
    print("PIOLET :", repondre(db, C, "essai", input("Vous : ")))