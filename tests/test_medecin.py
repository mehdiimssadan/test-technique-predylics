from pathlib import Path
import pytest
from medecin.logic import handle, open_db

F = Path(__file__).parent / "fixtures"
CFG = {"doctor_alert_number": "999", "patients": {"111": {"id": "P01", "ordonnance": "ordonnance-P01.pdf"}}}

class Fake:
    def __init__(self, pdf): self.pdf, self.sent, self.alerts = pdf, [], []
    def download(self, _): return self.pdf
    def send_pdf(self, to, data, name): self.sent.append((to, name))
    def send_text(self, to, text): self.alerts.append(to)

def msg(i="m1", phone="111"):
    return {"id": i, "from": phone, "type": "document", "document": {"id": "x", "mime_type": "application/pdf"}}

def run(wa, db, m, cfg=CFG): return handle(m, wa, db, cfg, F)

def test_envoi_et_anti_doublons():
    wa, db = Fake((F / "bilan-P01.pdf").read_bytes()), open_db(":memory:")
    assert run(wa, db, msg()) == "sent"
    assert run(wa, db, msg()) == "duplicate"
    assert run(wa, db, msg("m2")) == "already_sent"
    assert wa.sent == [("111", "ordonnance-P01.pdf")]

@pytest.mark.parametrize("pdf,phone", [("bilan-P02.pdf", "111"), ("bilan-P01.pdf", "222"), ("ordonnance-P01.pdf", "111"), (None, "111")])
def test_bloque(pdf, phone):
    wa = Fake((F / pdf).read_bytes() if pdf else b"illisible")
    assert run(wa, open_db(":memory:"), msg(phone=phone)) == "blocked"
    assert wa.sent == [] and wa.alerts == ["999"]

@pytest.mark.parametrize("name", [None, "ordonnance-P02.pdf"])
def test_ordonnance_absente_ou_erronee(name):
    cfg = {**CFG, "patients": {"111": {"id": "P01", "ordonnance": name}}}
    wa = Fake((F / "bilan-P01.pdf").read_bytes())
    assert run(wa, open_db(":memory:"), msg(), cfg) == "blocked" and not wa.sent