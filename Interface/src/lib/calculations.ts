import type { InvoiceItem, InvoiceTotals } from '@/types/models';

/**
 * Aperçu local pendant la saisie uniquement. Les montants qui font foi sont recalculés
 * par le serveur (Python, Decimal) avec la même règle : arrondi à l'unité (FCFA), par ligne,
 * remise appliquée avant la TVA.
 */
export function roundXof(value: number): number {
  return Math.sign(value) * Math.round(Math.abs(value) + Number.EPSILON);
}

/** Conservé pour compatibilité : arrondi monétaire à l'unité (le FCFA n'a pas de centimes). */
export const round2 = roundXof;

/** HT net d'une ligne : base brute arrondie − remise arrondie. */
export function ligneHT(item: Pick<InvoiceItem, 'quantite' | 'prixUnitaire' | 'remise'>): number {
  const brut = roundXof(item.quantite * item.prixUnitaire);
  return brut - roundXof((brut * (item.remise ?? 0)) / 100);
}

/** Recalcule les totaux d'une facture à partir de ses lignes uniquement. */
export function computeTotals(items: InvoiceItem[]): InvoiceTotals {
  let totalHT = 0;
  let totalTVA = 0;
  let totalRemise = 0;
  for (const item of items) {
    const brut = roundXof(item.quantite * item.prixUnitaire);
    const ht = ligneHT(item);
    totalRemise += brut - ht;
    totalHT += ht;
    totalTVA += roundXof((ht * item.tva) / 100);
  }
  return { totalHT, totalTVA, totalTTC: totalHT + totalTVA, totalRemise };
}
