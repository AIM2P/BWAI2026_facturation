"""Génération PDF (ReportLab) : facture (brouillon ou émission simulée) et documents source de démo."""
import io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .calculations import compute_totals, line_ht


def _fmt(v) -> str:
    return f"{int(round(float(v))):,}".replace(",", " ")


def invoice_pdf(inv: dict) -> bytes:
    """inv : facture au format interface. Filigrane BROUILLON tant qu'elle n'est pas émise."""
    emise = inv.get("statut") == "emise"
    avoir = inv.get("typeDocument") == "avoir"
    label = ("AVOIR — ÉMISSION SIMULÉE" if avoir else "FACTURE — ÉMISSION SIMULÉE") if emise else "BROUILLON — NON VALABLE"
    totals = compute_totals(inv["items"]) if inv.get("items") else {"totalHT": 0, "totalTVA": 0, "totalTTC": 0}
    buf = io.BytesIO()

    def watermark(c, _doc):
        if not emise:
            c.saveState()
            c.setFont("Helvetica-Bold", 60)
            c.setFillColor(colors.Color(0.85, 0.2, 0.2, alpha=0.12))
            c.translate(300, 420)
            c.rotate(35)
            c.drawCentredString(0, 0, "BROUILLON")
            c.restoreState()
        c.setFont("Helvetica-Oblique", 8)
        c.setFillColor(colors.grey)
        c.drawString(18 * mm, 10 * mm, "Document de démonstration — données fictives — aucune valeur fiscale ou légale.")

    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm)
    story = [
        Paragraph(f"<b>{label}</b>", styles["Title"]),
        Paragraph(f"<b>Numéro :</b> {inv.get('numero')}"
                  + ("" if emise else " <i>(provisoire — numéro définitif attribué à l'émission)</i>"), styles["Normal"]),
        Paragraph(f"<b>Émetteur :</b> {inv.get('fournisseurNom') or '—'}", styles["Normal"]),
        Paragraph(f"<b>Client :</b> {inv.get('clientNom') or '—'}", styles["Normal"]),
        Paragraph(f"<b>Date :</b> {inv.get('dateFacture') or '—'} &nbsp;&nbsp; <b>Échéance :</b> {inv.get('dateEcheance') or '—'}"
                  + (f" &nbsp;&nbsp; <b>Conditions :</b> {inv['conditionsPaiement']}" if inv.get("conditionsPaiement") else ""),
                  styles["Normal"]),
        Paragraph(f"<b>Objet :</b> {inv.get('objet') or '—'}", styles["Normal"]),
    ]
    if inv.get("rectifieNumero"):
        story.append(Paragraph(f"<b>Facture rectificative de :</b> {inv['rectifieNumero']} "
                               f"(avoir(s) {', '.join(inv.get('avoirsLies') or [])})", styles["Normal"]))
    em = inv.get("emission") or {}
    if emise and em:
        story.append(Paragraph(f"<b>Envoi simulé :</b> {em.get('canalLibelle')} — {em.get('destinataire')} &nbsp;&nbsp; "
                               f"<b>Réf. mobile money :</b> {em.get('referencePaiement')} <i>(fictive)</i>", styles["Normal"]))
    if avoir:
        story.append(Paragraph(f"<b>Avoir sur la facture :</b> {inv.get('avoirDeNumero')} &nbsp;&nbsp; "
                               f"<b>Motif :</b> {inv.get('motif') or '—'}", styles["Normal"]))
    elif inv.get("avoirs"):
        refs = ", ".join(f"{a['numero']} ({_fmt(a['totalTTC'])} FCFA)" for a in inv["avoirs"])
        story.append(Paragraph(f"<b>Avoirs émis sur cette facture :</b> {refs} — <b>reste dû :</b> "
                               f"{_fmt(inv.get('resteDu', 0))} FCFA", styles["Normal"]))
    story.append(Spacer(1, 8 * mm))
    rows = [["Désignation", "Qté", "PU HT", "Remise", "TVA %", "Total HT"]]
    for it in inv.get("items", []):
        rem = it.get("remise") or 0
        rows.append([Paragraph(str(it.get("designation") or "—"), styles["BodyText"]), str(it.get("quantite")),
                     _fmt(it.get("prixUnitaire") or 0), f"{rem} %" if rem else "—", f"{it.get('tva')} %",
                     _fmt(line_ht(it.get("quantite") or 0, it.get("prixUnitaire") or 0, rem))])
    t = Table(rows, colWidths=[70 * mm, 13 * mm, 26 * mm, 16 * mm, 15 * mm, 32 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e3a5f")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d9e6")), ("FONTSIZE", (0, 0), (-1, -1), 9),
    ]))
    story += [t, Spacer(1, 6 * mm)]
    tot_rows = [["Total HT", f"{_fmt(totals['totalHT'])} FCFA"], ["TVA", f"{_fmt(totals['totalTVA'])} FCFA"],
                ["Total TTC", f"{_fmt(totals['totalTTC'])} FCFA"]]
    if totals.get("totalRemise"):
        tot_rows.insert(0, ["dont remises", f"{_fmt(totals['totalRemise'])} FCFA"])
    tot = Table(tot_rows, colWidths=[40 * mm, 45 * mm], hAlign="RIGHT")
    tot.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"), ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                             ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.black)]))
    story += [tot, Spacer(1, 6 * mm),
              Paragraph("Totaux recalculés de façon déterministe (Decimal, arrondi à l'unité) à partir des lignes.",
                        styles["Italic"])]
    doc.build(story, onFirstPage=watermark, onLaterPages=watermark)
    return buf.getvalue()


def make_source_pdf(spec: dict) -> bytes:
    """Document source fictif (devis/facture) dans le format reconnu par src/document_parser.py.

    spec : kind, numero, fournisseur, client, date, echeance?, conditions?, ifu?, mecef?,
           lines [(ref, designation, qte, pu, tva[, remise %])], totals {ht, tva, ttc}? (sinon calculés)
    Une valeur None dans une ligne laisse la cellule vide (pour tester les champs manquants).
    """
    with_discount = any(len(ln) > 5 for ln in spec["lines"])
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800

    def line(txt, font="Helvetica", size=10):
        nonlocal y
        c.setFont(font, size)
        c.drawString(50, y, txt)
        y -= 17

    line(f"{'DEVIS' if spec['kind'] == 'devis' else 'FACTURE'} N° {spec['numero']}", "Helvetica-Bold", 14)
    if spec.get("fournisseur"):
        line(f"Fournisseur : {spec['fournisseur']}")
    if spec.get("ifu"):
        line(f"IFU : {spec['ifu']}")
    if spec.get("client"):
        line(f"Client : {spec['client']}")
    if spec.get("date"):
        line(f"Date : {spec['date']}")
    if spec.get("echeance"):
        line(f"Échéance : {spec['echeance']}")
    if spec.get("conditions"):
        line(f"Conditions de paiement : {spec['conditions']}")
    y -= 8
    line("Réf | Désignation | Qté | PU HT | TVA %" + (" | Remise %" if with_discount else ""), "Helvetica-Bold")
    for ln in spec["lines"]:
        ref, des, q, pu, tva = ln[:5]
        cells = [ref, des, "" if q is None else str(q), "" if pu is None else _fmt(pu), "" if tva is None else str(tva)]
        if with_discount:
            cells.append(str(ln[5]) if len(ln) > 5 and ln[5] else "")
        line(" | ".join(cells))
    y -= 8
    tot = spec.get("totals")
    if tot is None:
        calc = compute_totals([{"quantite": ln[2] or 0, "prixUnitaire": ln[3] or 0, "tva": ln[4] or 0,
                                "remise": (ln[5] if len(ln) > 5 else 0) or 0} for ln in spec["lines"]])
        tot = {"ht": calc["totalHT"], "tva": calc["totalTVA"], "ttc": calc["totalTTC"]}
    line(f"Total HT : {_fmt(tot['ht'])}")
    line(f"TVA : {_fmt(tot['tva'])}")
    line(f"Total TTC : {_fmt(tot['ttc'])}", "Helvetica-Bold")
    if spec.get("mecef"):
        y -= 8
        line(f"Code MECeF/DGI : {spec['mecef']}")
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, "Document fictif généré pour la démonstration BWAI 2026.")
    c.save()
    return buf.getvalue()


def make_delivery_pdf(spec: dict) -> bytes:
    """Bon de livraison fictif : spec numero, fournisseur, client, date, commande, lines [(ref, des, commandé, livré)]."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800

    def line(txt, font="Helvetica", size=10):
        nonlocal y
        c.setFont(font, size)
        c.drawString(50, y, txt)
        y -= 17

    line(f"BON DE LIVRAISON N° {spec['numero']}", "Helvetica-Bold", 14)
    line(f"Fournisseur : {spec['fournisseur']}")
    line(f"Client : {spec['client']}")
    line(f"Date de livraison : {spec['date']}")
    if spec.get("commande"):
        line(f"Commande : {spec['commande']}")
    y -= 8
    line("Réf | Désignation | Qté commandée | Qté livrée", "Helvetica-Bold")
    for ref, des, cmd, liv in spec["lines"]:
        line(f"{ref} | {des} | {cmd} | {liv}")
    y -= 8
    line("Réserves à la livraison : " + (spec.get("reserves") or "aucune"))
    line("Signature du réceptionnaire : ____________________")
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(50, 40, "Document fictif généré pour la démonstration BWAI 2026.")
    c.save()
    return buf.getvalue()
