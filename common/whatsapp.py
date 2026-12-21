import hashlib, hmac, os
import httpx

class WhatsApp:
    def __init__(self):
        v = os.getenv("GRAPH_VERSION", "v23.0")
        self.base = f"https://graph.facebook.com/{v}"
        self.phone_id = os.environ["PHONE_NUMBER_ID"]
        self.http = httpx.Client(headers={"Authorization": f"Bearer {os.environ['WHATSAPP_TOKEN']}"}, timeout=30)

    def _ok(self, r):
        r.raise_for_status()
        return r.json()

    def download(self, media_id, limit=5_000_000):
        url = self._ok(self.http.get(f"{self.base}/{media_id}"))["url"]
        r = self.http.get(url)
        r.raise_for_status()
        if len(r.content) > limit:
            raise ValueError("fichier trop volumineux")
        return r.content

    def _send(self, to, kind, body):
        return self._ok(self.http.post(f"{self.base}/{self.phone_id}/messages",
            json={"messaging_product": "whatsapp", "to": to, "type": kind, kind: body}))

    def send_text(self, to, text):
        return self._send(to, "text", {"body": text})

    def send_pdf(self, to, data, name):
        media = self._ok(self.http.post(f"{self.base}/{self.phone_id}/media",
            data={"messaging_product": "whatsapp"},
            files={"file": (name, data, "application/pdf")}))
        return self._send(to, "document", {"id": media["id"], "filename": name})

def valid_signature(body: bytes, header: str, secret: str) -> bool:
    expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return bool(secret) and hmac.compare_digest(expected.encode(), header.encode())