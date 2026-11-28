export type InvoiceStatus =
  | 'brouillon'
  | 'en_traitement'
  | 'en_attente_validation'
  | 'approuvee'
  | 'emise'
  | 'rejetee';

export type PartnerType = 'client' | 'fournisseur';

export interface Partner {
  id: string;
  type: PartnerType;
  nom: string;
  nif: string; // identifiant fiscal
  email: string;
  telephone: string;
  adresse: string;
  ville: string;
  categorie: string;
  actif: boolean;
}

export interface Product {
  id: string;
  reference: string;
  designation: string;
  categorie: string;
  prixUnitaire: number;
  tva: number; // 0 | 9 | 18
  unite: string;
  actif: boolean;
}

export type ExtractionConfidence = 'valide' | 'a_verifier' | 'incoherent';

export interface ExtractedItem {
  id: string;
  reference?: string | null;
  designation: ExtractedField<string>;
  quantite: ExtractedField<number>;
  prixUnitaire: ExtractedField<number>;
  tva: ExtractedField<number>;
  /** Remise en % lue sur le document (0 si aucune). */
  remise?: ExtractedField<number>;
}

export interface ExtractedField<T> {
  value: T;
  confidence: ExtractionConfidence;
  /** Message d'anomalie détectée (calcul incorrect, produit inconnu, etc.) */
  message?: string;
  /** Extrait du document dont la valeur a été lue (traçabilité) */
  source?: string;
  page?: number;
  /** Valeur calculée par le code (ex. échéance déduite des conditions de paiement), pas lue. */
  calculee?: boolean;
}

export interface ExtractedDocument {
  id: string;
  documentId: string;
  numeroFacture: ExtractedField<string>;
  dateFacture: ExtractedField<string>;
  dateEcheance: ExtractedField<string>;
  conditionsPaiement?: ExtractedField<string>;
  client: ExtractedField<string>;
  fournisseur: ExtractedField<string>;
  items: ExtractedItem[];
  totalHTCalcule: number;
  totalTVACalcule: number;
  totalTTCCalcule: number;
  totalHTOcr: ExtractedField<number>;
  totalTVAOcr: ExtractedField<number>;
  totalTTCOcr: ExtractedField<number>;
  kind?: 'facture' | 'devis';
  /** Moteur utilisé : règles déterministes, OCR, modèle local… */
  extracteur?: string;
  fiscal?: { ifu?: string | null; codeMecef?: string | null };
}

export interface DocumentInfo {
  id: string;
  nom: string;
  type: 'facture_fournisseur' | 'facture_client' | 'devis' | 'autre';
  taille: number; // octets
  pages: number;
  statutExtraction: 'en_attente' | 'en_cours' | 'termine' | 'echec';
  dateUpload: string; // ISO
  extraction?: ExtractedDocument | null;
  erreur?: string | null;
  /** Facture créée à partir de ce document (une seule par document) */
  invoiceId?: string | null;
}

export interface InvoiceItem {
  id: string;
  reference?: string | null;
  designation: string;
  quantite: number;
  prixUnitaire: number;
  tva: number;
  /** Remise en % appliquée avant TVA (0 si aucune). */
  remise?: number;
  /** Sur un avoir : ligne de la facture d'origine créditée (quantité négative). */
  ligneOrigine?: string;
}

export interface DeliveryLine {
  reference?: string | null;
  designation?: string | null;
  quantiteCommandee?: number | null;
  quantiteLivree: number | null;
  source?: string;
  corrigee?: boolean;
}

/** Bon de livraison rattaché à la facture : quantités livrées comparées aux quantités facturées. */
export interface Delivery {
  numero?: string | null;
  date?: string | null;
  clientNom?: string | null;
  fournisseurNom?: string | null;
  commande?: string | null;
  lignes: DeliveryLine[];
  documentNom?: string;
  fichier?: string;
  source?: 'pdf' | 'saisie';
}

export type Canal = 'courriel' | 'sms' | 'whatsapp';

/** Émission simulée : canal, destinataire, message ; la référence mobile money est fictive. */
export interface Emission {
  canal: Canal;
  canalLibelle: string;
  destinataire: string;
  message: string;
  referencePaiement: string;
  referenceFictive: boolean;
  date: string;
}

export type ModePaiement = 'virement' | 'especes' | 'cheque' | 'mobile_money';

export interface Paiement {
  mode: ModePaiement;
  modeLibelle: string;
  reference: string;
  montant: number;
  referenceFictive: boolean;
}

export type Role = 'lecture' | 'saisie' | 'approbation';

export interface Utilisateur {
  login: string;
  nom: string;
  role: Role;
  roleLibelle: string;
}

export interface AvoirResume {
  id: string;
  numero: string;
  date: string;
  motif: string;
  totalTTC: number; // négatif
}

export interface InvoiceTotals {
  totalHT: number;
  totalTVA: number;
  totalTTC: number;
  totalRemise?: number;
}

export interface Invoice {
  id: string;
  numero: string;
  objet: string;
  dateFacture: string; // ISO
  dateEcheance: string; // ISO
  clientNom: string;
  fournisseurNom: string;
  items: InvoiceItem[];
  totals: InvoiceTotals; // recalculés côté service, jamais lus depuis l'OCR
  statut: InvoiceStatus;
  documentId?: string | null;
  anomalieCount: number;
  /** Numéro lu sur le document source (devis / facture fournisseur) */
  refSource?: string | null;
  /** Numéro provisoire (PROV-…) : le numéro définitif est attribué à l'émission */
  numeroProvisoire?: string | null;
  dateEmission?: string | null;
  datePaiement?: string | null;
  /** « avoir » : document de correction d'une facture émise (montants négatifs). */
  typeDocument?: 'facture' | 'avoir';
  avoirDe?: string | null;
  avoirDeNumero?: string | null;
  motif?: string | null;
  /** Sur une facture émise : avoirs émis, montant crédité et reste dû (TTC). */
  avoirs?: AvoirResume[];
  montantCredite?: number;
  resteDu?: number;
  /** Version du contenu : envoyée avec chaque action pour refuser une décision prise sur une version périmée. */
  version: number;
  conditionsPaiement?: string;
  livraison?: Delivery | null;
  emission?: Emission | null;
  paiement?: Paiement | null;
  /** Facture rectificative : facture d'origine corrigée par avoir. */
  rectifie?: string | null;
  rectifieNumero?: string | null;
  avoirsLies?: string[] | null;
  rectifieePar?: Array<{ id: string; numero: string; statut: InvoiceStatus }>;
  modifiePar?: string | null;
}

export type AnomalieType =
  | 'doublon'
  | 'calcul'
  | 'information_manquante'
  | 'date_invalide'
  | 'montant_inhabituel'
  | 'produit_inconnu'
  | 'fournisseur_inconnu'
  | 'client_inconnu'
  | 'livraison';

export type AnomalieSeverite = 'critique' | 'majeure' | 'mineure';
export type AnomalieStatut = 'nouvelle' | 'corrigee' | 'acceptee' | 'rejetee';

export interface Anomalie {
  id: string;
  type: AnomalieType;
  severite: AnomalieSeverite;
  statut: AnomalieStatut;
  titre: string;
  description: string;
  documentId?: string;
  invoiceId?: string;
  champ?: string;
  valeurDetectee?: string;
  valeurAttendue?: string;
  dateDetection: string; // ISO
}

export type AuditAction =
  | 'upload'
  | 'extraction'
  | 'correction'
  | 'validation'
  | 'rejet'
  | 'emission'
  | 'creation'
  | 'modification'
  | 'anomalie_resolue'
  | 'relance'
  | 'paiement'
  | 'avoir'
  | 'connexion';

/** Relance d'impayé calculée par le serveur (niveaux J+1 / J+15 / J+30). */
export interface Reminder {
  invoiceId: string;
  numero: string;
  clientNom: string;
  montantTTC: number;
  dateEcheance: string;
  joursRetard: number;
  niveau: 1 | 2 | 3;
  ton: string;
  brouillon: string;
  source: string;
  derniereRelance: { niveau: number; date: string; utilisateur: string } | null;
}

export interface BackendHealth {
  ok: boolean;
  ocr: boolean;
  extraction: 'regles' | 'hybride' | 'ollama' | string;
  modele: { disponible: boolean; modele: string; detail: string } | null;
  db: string;
  quatreYeux?: boolean;
}

export interface AuditEntry {
  id: string;
  utilisateur: string;
  action: AuditAction;
  libelle: string;
  documentNom?: string;
  entite?: string;
  statut: 'succes' | 'echec' | 'avertissement';
  date: string; // ISO
}

export interface MonthlyActivity {
  mois: string; // ex. "Jan"
  facturesTraitees: number;
  montantTotal: number; // FCFA
}

export interface DashboardStats {
  facturesTraitees: number;
  enAttenteValidation: number;
  facturesEmises: number;
  anomaliesDetectees: number;
  montantTotal: number;
}
