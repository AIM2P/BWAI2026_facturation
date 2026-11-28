"""Moteur de calcul déterministe (Decimal uniquement, jamais float).

Règles explicites :
- arrondi ROUND_HALF_UP à l'unité (le FCFA/XOF n'a pas de subdivision) ;
- base brute ligne = arrondi(quantité × prix unitaire) ;
- remise ligne = arrondi(base brute × taux de remise / 100) — la remise s'applique AVANT la taxe ;
- HT ligne = base brute − remise ;
- TVA ligne = arrondi(HT ligne × taux / 100) ; TVA totale = somme des TVA lignes ;
- TTC = HT total + TVA totale.
Le taux de TVA est une donnée de la ligne (référentiel produit), pas une affirmation fiscale.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

UNIT = Decimal("1")


def to_decimal(value) -> Decimal | None:
    """Convertit en Decimal. None, '' ou valeur illisible -> None.

    Accepte « 1 935 000 », « 1935000,50 », « 1.935.000 » (points de milliers).
    """
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    s = str(value).replace(" ", "").replace(" ", "").replace(" ", "")
    s = s.replace("FCFA", "").replace("XOF", "").strip()
    if not s:
        return None
    if s.count(".") > 1:  # points utilisés comme séparateurs de milliers
        s = s.replace(".", "")
    s = s.replace(",", ".")
    try:
        return Decimal(s)
    except InvalidOperation:
        return None


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(UNIT, rounding=ROUND_HALF_UP)


def line_amounts(quantite, prix_unitaire, remise=0) -> tuple[Decimal, Decimal, Decimal]:
    """(base brute, montant de la remise, HT net) d'une ligne."""
    brut = money(Decimal(str(quantite)) * Decimal(str(prix_unitaire)))
    rem = money(brut * Decimal(str(remise or 0)) / Decimal("100"))
    return brut, rem, brut - rem


def line_ht(quantite, prix_unitaire, remise=0) -> Decimal:
    return line_amounts(quantite, prix_unitaire, remise)[2]


def compute_totals(items) -> dict:
    """items : itérable de dicts {quantite, prixUnitaire, tva, remise?}. Retourne des Decimal."""
    ht = tva = rem_total = Decimal("0")
    for it in items:
        _brut, rem, l_ht = line_amounts(it["quantite"], it["prixUnitaire"], it.get("remise") or 0)
        ht += l_ht
        rem_total += rem
        tva += money(l_ht * Decimal(str(it["tva"])) / Decimal("100"))
    return {"totalHT": money(ht), "totalTVA": money(tva), "totalTTC": money(ht + tva), "totalRemise": money(rem_total)}


def as_number(d: Decimal):
    """Sérialisation JSON : entier si possible, sinon float (affichage uniquement)."""
    return int(d) if d == d.to_integral_value() else float(d)
