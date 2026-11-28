"""Test de bout en bout PAR L'INTERFACE : clics réels dans le navigateur (Microsoft Edge sans fenêtre, piloté par CDP).

Usage (Windows, Edge installé) : python -m scripts.test_interface
Démarre son propre serveur sur un port libre avec une base temporaire (la base var/ n'est pas touchée), puis
rejoue le parcours de la vidéo en cliquant les vrais boutons et vérifie chaque texte affiché :
connexion (formulaire) -> import -> corrections -> facture -> bon de livraison -> rôle saisie sans « Approuver »
-> correction de quantité -> déconnexion -> connexion approbateur -> refus -> anomalies acceptées -> approbation
-> émission WhatsApp -> avoir -> reste dû. Code de sortie 0 si tout passe.
"""
import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "data" / "demo_pdfs"
EDGE_CANDIDATES = [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                   Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")]
SET = """(sel, v, idx) => { const el = document.querySelectorAll(sel)[idx || 0];
  const proto = el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype;
  Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
  el.dispatchEvent(new Event(el.tagName === 'SELECT' ? 'change' : 'input', {bubbles: true})); return true; }"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Ui:
    def __init__(self, base: str, out: Path):
        self.base, self.out, self.n, self.results = base, out, 0, []
        edge = next((p for p in EDGE_CANDIDATES if p.exists()), None)
        if edge is None:
            raise SystemExit("Microsoft Edge introuvable : test d'interface impossible sur ce poste.")
        port = free_port()
        self.proc = subprocess.Popen([str(edge), "--headless=new", "--disable-gpu", f"--remote-debugging-port={port}",
                                      f"--user-data-dir={tempfile.mkdtemp()}", "--window-size=1440,1000", "about:blank"])
        for _ in range(60):
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2).read())
                page = next(t for t in targets if t["type"] == "page")
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        self.ws = connect(page["webSocketDebuggerUrl"], max_size=80_000_000)

    def cmd(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            m = json.loads(self.ws.recv())
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m.get("result", {})

    def js(self, expr):
        r = self.cmd("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r["result"].get("value")

    def shot(self, name):
        (self.out / f"{name}.png").write_bytes(base64.b64decode(self.cmd("Page.captureScreenshot", format="png")["data"]))

    def wait_text(self, text, timeout=20):
        for _ in range(int(timeout * 4)):  # espaces insécables (séparateur de milliers) normalisées
            if self.js(f"document.body.innerText.replace(/[\\u202f\\u00a0]/g, ' ').includes({json.dumps(text)})"):
                return
            time.sleep(0.25)
        self.shot("ECHEC_" + "".join(c if c.isalnum() else "_" for c in text[:24]))
        raise AssertionError(f"texte absent : {text}")

    def step(self, name, ok=True):
        self.results.append((name, ok))
        print(("OK     " if ok else "ÉCHEC  ") + name)

    def goto(self, path):
        self.cmd("Page.navigate", url=self.base + path)
        time.sleep(1.5)

    def set_value(self, selector, value, idx=0):
        return self.js(f"({SET})({json.dumps(selector)}, {json.dumps(str(value))}, {idx})")

    def click(self, text):
        ok = self.js(f"""(() => {{ const b = [...document.querySelectorAll('button')].find(x =>
            x.innerText.trim().includes({json.dumps(text)}) && !x.disabled); if (!b) return false; b.click(); return true; }})()""")
        if not ok:
            self.shot("ECHEC_clic_" + "".join(c if c.isalnum() else "_" for c in text[:20]))
            raise AssertionError(f"bouton introuvable : {text}")
        time.sleep(1.2)

    def has_button(self, text):
        return self.js(f"[...document.querySelectorAll('button')].some(x => x.innerText.trim().includes({json.dumps(text)}))")

    def upload(self, path):
        doc = self.cmd("DOM.getDocument", depth=-1)
        node = self.cmd("DOM.querySelector", nodeId=doc["root"]["nodeId"], selector="input[type=file]")["nodeId"]
        self.cmd("DOM.setFileInputFiles", nodeId=node, files=[str(path)])

    def login(self, user, pwd):
        self.goto("/")
        self.wait_text("Connexion")
        self.set_value("#login", user)
        self.set_value("#mdp", pwd)
        self.click("Se connecter")
        self.wait_text("Tableau de bord")

    def close(self):
        try:
            self.cmd("Browser.close")
        except Exception:  # noqa: BLE001
            pass
        self.proc.wait(timeout=20)


def parcours(ui: Ui, comptes: dict):
    ui.cmd("Emulation.setDeviceMetricsOverride", width=1440, height=1100, deviceScaleFactor=1, mobile=False)
    ui.cmd("DOM.enable")
    ui.goto("/")
    ui.wait_text("Comptes de test")
    ui.step("écran de connexion avec les identifiants de test")
    ui.set_value("#login", "inconnu@example.com")
    ui.set_value("#mdp", "faux")
    ui.click("Se connecter")
    ui.wait_text("Identifiant ou mot de passe incorrect")
    ui.step("identifiant inconnu refusé")

    ui.login("koffi", comptes["koffi"])
    ui.wait_text("Saisie (comptable)")
    ui.step("connexion du rôle saisie par le formulaire")
    ui.goto("/documents")
    ui.upload(DEMO / "2_facture_globaloffice_anomalies.pdf")
    ui.wait_text("2_facture_globaloffice_anomalies.pdf")
    time.sleep(2)
    doc = ui.js("fetch('/api/state').then(r=>r.json()).then(s=>s.documents.find(d=>d.nom.startsWith('2_facture')))")
    ui.step("import du PDF")
    ui.upload(DEMO / "2_facture_globaloffice_anomalies.pdf")
    ui.wait_text("aucun doublon créé")
    ui.step("réimport du même fichier : aucun doublon")

    ui.goto(f"/extraction/{doc['id']}")
    ui.wait_text("écart de 20,0 %")
    ui.wait_text("Taux catalogue : 18 %")
    ui.step("extraction : prix et TVA incohérents signalés, remise lue")
    ui.set_value("input[type=date]", "2026-12-21", 1)  # échéance
    ui.set_value("input[type=number]", 18, 7)          # TVA de la 2e ligne
    time.sleep(1.5)
    ui.wait_text("2 736 774")
    ui.step("corrections saisies : TTC recalculé 2 736 774 FCFA")
    ui.click("Valider et créer la facture")
    ui.wait_text("PROV-00012")
    inv_id = ui.js("location.pathname.split('/').pop()")
    ui.step("facture PROV-00012 créée")

    ui.upload(DEMO / "2b_bon_livraison_globaloffice.pdf")
    ui.wait_text("Écart : bloque l'approbation")
    ui.step("bon de livraison : écart facturé / livré affiché")
    ui.step("pas de bouton « Approuver » pour le rôle saisie", not ui.has_button("Approuver"))
    ui.click("Modifier")
    ui.set_value("table input[type=number]", 3, 0)  # quantité du bureau
    ui.click("Enregistrer et soumettre à validation")
    time.sleep(1.5)
    ui.wait_text("Conforme")
    ui.step("quantité corrigée : livraison conforme",
            not ui.js("document.body.innerText.includes(\"Écart : bloque l'approbation\")"))

    ui.js("[...document.querySelectorAll('button')].find(b => b.title === 'Se déconnecter').click()")
    ui.wait_text("Connexion")
    ui.step("déconnexion")
    ui.login("awa", comptes["awa"])
    ui.goto(f"/factures/{inv_id}")
    ui.wait_text("PROV-00012")
    ui.click("Approuver")
    ui.wait_text("Approbation refusée : 2 anomalie(s) bloquante(s)")
    ui.step("approbation refusée : 2 anomalies bloquantes")

    ui.goto("/anomalies")
    ui.wait_text("Prix hors tolérance catalogue")
    for _ in range(4):  # « Accepter » sur les anomalies MAJEURES de cette facture (la mineure reste)
        ui.js("""(() => { const card = [...document.querySelectorAll('div.card')].find(c => c.innerText.includes('PROV-00012')
                 && /majeure/i.test(c.innerText) && [...c.querySelectorAll('button')].some(b => b.innerText.includes('Accepter')));
              if (card) [...card.querySelectorAll('button')].find(b => b.innerText.includes('Accepter')).click(); })()""")
        time.sleep(1.5)
    restantes = ui.js(f"fetch('/api/state').then(r=>r.json()).then(s=>s.anomalies.filter(a=>a.invoiceId==='{inv_id}' "
                      "&& a.statut==='nouvelle' && a.severite==='majeure').length)")
    ui.step("anomalies majeures acceptées par l'approbateur", restantes == 0)

    ui.goto(f"/factures/{inv_id}")
    ui.wait_text("PROV-00012")
    ui.click("Approuver")
    ui.wait_text("Approuvée.")
    ui.set_value("select[title=\"Canal d'envoi simulé\"]", "whatsapp")
    ui.click("Émettre (simulé)")
    ui.wait_text("FAC-2026-00005")
    ui.wait_text("Envoi simulé par WhatsApp")
    ui.wait_text("MOMO-FICTIF-FAC-2026-00005")
    ui.step("émission WhatsApp : FAC-2026-00005, référence mobile money fictive")

    ui.click("Établir un avoir")
    ui.set_value("input[type=number]", 1, 0)
    ui.set_value("input[placeholder^='Ex. : 2 ordinateurs']", "1 bureau livré endommagé")
    ui.click("Émettre l'avoir (simulé)")
    ui.wait_text("AV-2026-00001")
    ui.step("avoir AV-2026-00001 émis")
    ui.goto(f"/factures/{inv_id}")
    ui.wait_text("1 533 174")
    ui.step("reste dû 1 533 174 FCFA")


def main() -> int:
    seed = json.loads((ROOT / "data" / "seed.json").read_text(encoding="utf-8"))
    comptes = {u["login"]: u["motDePasse"] for u in seed["users"]}  # comptes de test fictifs du jeu de démo
    tmp = Path(tempfile.mkdtemp(prefix="nova_ui_"))
    port = free_port()
    env = dict(os.environ, NOVA_DB=str(tmp / "nova.db"), NOVA_UPLOADS=str(tmp / "up"), NOVA_EXTRACTION="regles")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1",
                               "--port", str(port)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(60):
            try:
                urllib.request.urlopen(base + "/api/health", timeout=2)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        ui = Ui(base, tmp)
        try:
            parcours(ui, comptes)
        except Exception as exc:  # noqa: BLE001
            ui.step(f"interruption : {exc}", False)
        finally:
            ui.close()
    finally:
        server.terminate()
        server.wait(timeout=20)
    ok = sum(r for _, r in ui.results)
    print(f"{ok}/{len(ui.results)} étapes réussies" + ("" if ok == len(ui.results) else f" — captures d'échec dans {tmp}"))
    return 0 if ok == len(ui.results) else 1


if __name__ == "__main__":
    sys.exit(main())
