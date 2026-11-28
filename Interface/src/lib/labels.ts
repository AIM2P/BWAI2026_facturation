import type { InvoiceStatus } from '@/types/models';

export const STATUT_LABELS: Record<InvoiceStatus, string> = {
  brouillon: 'Brouillon',
  en_traitement: 'En traitement',
  en_attente_validation: 'En attente de validation',
  approuvee: 'Approuvée',
  emise: 'Émise',
  rejetee: 'Rejetée',
};

export const STATUT_STYLES: Record<InvoiceStatus, string> = {
  brouillon: 'bg-navy-100 text-navy-700',
  en_traitement: 'bg-teal-50 text-teal-700',
  en_attente_validation: 'bg-warning-50 text-warning-700',
  approuvee: 'bg-success-50 text-success-700',
  emise: 'bg-navy-800 text-white',
  rejetee: 'bg-danger-50 text-danger-600',
};

export const SEVERITE_STYLES: Record<string, string> = {
  critique: 'bg-danger-50 text-danger-600',
  majeure: 'bg-warning-50 text-warning-700',
  mineure: 'bg-navy-100 text-navy-700',
};

export const TYPE_ANOMALIE_LABELS: Record<string, string> = {
  doublon: 'Doublon',
  calcul: 'Calcul incorrect',
  information_manquante: 'Information manquante',
  date_invalide: 'Date invalide',
  montant_inhabituel: 'Montant inhabituel',
  produit_inconnu: 'Produit inconnu',
  fournisseur_inconnu: 'Fournisseur inconnu',
  client_inconnu: 'Client inconnu',
  livraison: 'Livraison / pièces',
};
