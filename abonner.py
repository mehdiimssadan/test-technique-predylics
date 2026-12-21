import os
import httpx
from dotenv import load_dotenv

load_dotenv()
url = "https://graph.facebook.com/v23.0/1672754740987662/subscribed_apps"
headers = {"Authorization": f"Bearer {os.environ['WHATSAPP_TOKEN']}"}

print("Abonnement :", httpx.post(url, headers=headers).text)
print("Applications abonnées :", httpx.get(url, headers=headers).text)