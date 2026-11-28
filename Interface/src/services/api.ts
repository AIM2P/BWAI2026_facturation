import type {
  Anomalie,
  AuditEntry,
  BackendHealth,
  DashboardStats,
  DocumentInfo,
  ExtractedDocument,
  ExtractedField,
  Invoice,
  InvoiceItem,
  MonthlyActivity,
  Partner,
  Canal,
  ModePaiement,
  Product,
  Reminder,
  Role,
  Utilisateur,
} from '@/types/models';

// ---------------------------------------------------------------------------
// Couche API connectée au backend FastAPI (dossier backend/ du projet).
//
// Les pages lisent un cache local de façon synchrone (useSyncStore) ; chaque
// action est envoyée au serveur, qui applique les règles métier (calculs Decimal,
// contrôles, numérotation, audit), puis le cache est rechargé depuis le serveur.
// Le serveur est la seule source de vérité : rien n'est calculé ici qui fasse foi.
//
// Adresse : même origine par défaut (proxy Vite en dev, FastAPI en production),
// ou VITE_API_URL pour un backend distant.
//
// Accès : session ouverte par /auth/login (cookie HttpOnly posé par le serveur). L'auteur des
// actions inscrit au journal est l'utilisateur de la session, jamais une valeur envoyée par l'interface.
// ---------------------------------------------------------------------------

const API_URL = `${(import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')}/api`;
const RANG: Record<Role, number> = { lecture: 1, saisie: 2, approbation: 3 };

export type ConnectionStatus = 'loading' | 'login' | 'ready' | 'offline';
export interface Banner {
  kind: 'error' | 'info';
  text: string;
}

interface ServerState {
  invoices: Invoice[];
  documents: DocumentInfo[];
  anomalies: Anomalie[];
  partners: Partner[];
  products: Product[];
  audit: AuditEntry[];
  reminders: Reminder[];
}

class ApiError extends Error {}
/** Session absente ou expirée : l'interface affiche l'écran de connexion. */
class AuthRequired extends ApiError {}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (init.body && !(init.body instanceof FormData)) headers['Content-Type'] = 'application/json';
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    credentials: 'same-origin',
    headers: { ...headers, ...(init.headers ?? {}) },
  });
  if (res.status === 401 && path !== '/auth/login') throw new AuthRequired('Session expirée : reconnectez-vous.');
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (body?.detail) detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* corps non JSON */
    }
    throw new ApiError(detail);
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(body) });

class ApiStore {
  status: ConnectionStatus = 'loading';
  banner: Banner | null = null;
  health: BackendHealth | null = null;
  user: Utilisateur | null = null;

  private invoices: Invoice[] = [];
  private documents: DocumentInfo[] = [];
  private anomalies: Anomalie[] = [];
  private partners: Partner[] = [];
  private products: Product[] = [];
  private audit: AuditEntry[] = [];
  private reminders: Reminder[] = [];
  private listeners = new Set<() => void>();
  private extractionTimers = new Map<string, ReturnType<typeof setTimeout>>();
  private extractionVersion = new Map<string, number>();

  constructor() {
    void this.connect();
  }

  // -- abonnement / état de connexion -------------------------------------------
  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private emit() {
    this.listeners.forEach((l) => l());
  }

  async connect(): Promise<void> {
    this.status = 'loading';
    this.emit();
    try {
      this.health = await request<BackendHealth>('/health');
      this.user = await request<Utilisateur>('/auth/me');
      await this.refresh();
      this.status = 'ready';
    } catch (e) {
      this.status = e instanceof AuthRequired ? 'login' : 'offline';
      if (e instanceof AuthRequired) this.user = null;
    }
    this.emit();
  }

  /** Ouvre une session (comptes de test : voir README). Retourne le message d'erreur éventuel. */
  async login(login: string, motDePasse: string): Promise<string | null> {
    try {
      this.user = await request<Utilisateur>('/auth/login', json({ login, motDePasse }));
      this.banner = null;
      await this.connect();
      return null;
    } catch (e) {
      return e instanceof Error ? e.message : String(e);
    }
  }

  async logout(): Promise<void> {
    try {
      await request('/auth/logout', { method: 'POST' });
    } catch {
      /* session déjà fermée */
    }
    this.user = null;
    this.status = 'login';
    this.emit();
  }

  /** Le rôle de l'utilisateur permet-il l'action ? (le serveur vérifie de toute façon) */
  can(minimum: Role): boolean {
    return !!this.user && RANG[this.user.role] >= RANG[minimum];
  }

  async refresh(): Promise<void> {
    const s = await request<ServerState>('/state');
    this.invoices = s.invoices;
    this.documents = s.documents;
    this.anomalies = s.anomalies;
    this.partners = s.partners;
    this.products = s.products;
    this.audit = s.audit;
    this.reminders = s.reminders;
    this.emit();
  }

  dismissBanner() {
    this.banner = null;
    this.emit();
  }

  private notify(kind: Banner['kind'], text: string) {
    this.banner = { kind, text };
    this.emit();
  }

  /** Exécute une action serveur, recharge l'état, et affiche l'erreur métier éventuelle. */
  private async run<T>(action: () => Promise<T>): Promise<T | undefined> {
    try {
      const result = await action();
      if (this.banner?.kind === 'error') this.banner = null;
      await this.refresh();
      return result;
    } catch (e) {
      if (e instanceof AuthRequired) {
        this.user = null;
        this.status = 'login';
        this.emit();
        return undefined;
      }
      this.notify('error', e instanceof Error ? e.message : String(e));
      try {
        await this.refresh();
      } catch {
        this.status = 'offline';
        this.emit();
      }
      return undefined;
    }
  }

  // -- lecture (synchrone, depuis le cache) ----------------------------------------
  listInvoices(): Invoice[] {
    return [...this.invoices].sort(
      (a, b) => new Date(b.dateFacture || 0).getTime() - new Date(a.dateFacture || 0).getTime()
    );
  }

  getInvoice(id: string): Invoice | undefined {
    return this.invoices.find((i) => i.id === id);
  }

  listDocuments(): DocumentInfo[] {
    return [...this.documents].sort((a, b) => new Date(b.dateUpload).getTime() - new Date(a.dateUpload).getTime());
  }

  getDocument(id: string): DocumentInfo | undefined {
    return this.documents.find((d) => d.id === id);
  }

  listAnomalies(): Anomalie[] {
    return [...this.anomalies].sort(
      (a, b) => new Date(b.dateDetection).getTime() - new Date(a.dateDetection).getTime()
    );
  }

  /** Facture close (émise ou rejetée) : ses anomalies sont conservées pour l'historique, plus à traiter. */
  isClosedInvoice(invoiceId?: string | null): boolean {
    const inv = invoiceId ? this.getInvoice(invoiceId) : undefined;
    return inv ? inv.statut === 'emise' || inv.statut === 'rejetee' : false;
  }

  /** Anomalies qui attendent une décision humaine (factures encore ouvertes). */
  pendingAnomalies(): Anomalie[] {
    return this.anomalies.filter((a) => a.statut === 'nouvelle' && !this.isClosedInvoice(a.invoiceId));
  }

  listPartners(): Partner[] {
    return [...this.partners];
  }

  listProducts(): Product[] {
    return [...this.products];
  }

  listAudit(): AuditEntry[] {
    return [...this.audit];
  }

  listReminders(): Reminder[] {
    return [...this.reminders];
  }

  /** Les avoirs (montants négatifs) viennent en déduction des montants ; ils ne comptent pas comme factures. */
  dashboardStats(): DashboardStats {
    const actives = this.invoices.filter((i) => i.statut !== 'brouillon' && i.statut !== 'rejetee');
    const factures = actives.filter((i) => i.typeDocument !== 'avoir');
    return {
      facturesTraitees: factures.length,
      enAttenteValidation: this.invoices.filter((i) => i.statut === 'en_attente_validation').length,
      facturesEmises: factures.filter((i) => i.statut === 'emise').length,
      anomaliesDetectees: this.pendingAnomalies().length,
      montantTotal: actives.reduce((sum, i) => sum + i.totals.totalTTC, 0),
    };
  }

  /** Activité des 6 derniers mois présents dans les factures enregistrées (hors brouillons, avoirs déduits). */
  monthlyActivity(): MonthlyActivity[] {
    const byMonth = new Map<string, MonthlyActivity>();
    for (const inv of this.invoices) {
      if (inv.statut === 'brouillon' || inv.statut === 'rejetee' || !inv.dateFacture) continue;
      const key = inv.dateFacture.slice(0, 7);
      const label = new Date(`${key}-01T00:00:00`).toLocaleDateString('fr-FR', { month: 'short', year: '2-digit' });
      const m = byMonth.get(key) ?? { mois: label, facturesTraitees: 0, montantTotal: 0 };
      if (inv.typeDocument !== 'avoir') m.facturesTraitees += 1;
      m.montantTotal += inv.totals.totalTTC;
      byMonth.set(key, m);
    }
    return [...byMonth.entries()].sort(([a], [b]) => a.localeCompare(b)).slice(-6).map(([, v]) => v);
  }

  documentFileUrl(id: string): string {
    return `${API_URL}/documents/${id}/file`;
  }

  invoicePdfUrl(invoice: Invoice): string {
    return `${API_URL}/invoices/${invoice.id}/pdf?v=${encodeURIComponent(`${invoice.statut}-${invoice.numero}`)}`;
  }

  // -- documents ---------------------------------------------------------------------
  async uploadDocument(file: File): Promise<DocumentInfo | undefined> {
    const temp: DocumentInfo = {
      id: `tmp-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
      nom: file.name,
      type: 'facture_fournisseur',
      taille: file.size,
      pages: 0,
      statutExtraction: 'en_cours',
      dateUpload: new Date().toISOString(),
    };
    this.documents = [temp, ...this.documents];
    this.emit();
    const form = new FormData();
    form.append('file', file);
    const res = await this.run(() =>
      request<{ document: DocumentInfo; duplicate: boolean }>('/documents', { method: 'POST', body: form })
    );
    this.documents = this.documents.filter((d) => d.id !== temp.id);
    this.emit();
    if (res?.duplicate) {
      this.notify('info', `« ${file.name} » a déjà été importé : le dossier existant est réutilisé (aucun doublon créé).`);
    }
    return res?.document;
  }

  /**
   * Correction d'une extraction : mise à jour immédiate du cache (saisie fluide),
   * puis envoi au serveur après une courte pause de frappe. L'audit est écrit côté serveur.
   */
  saveExtraction(extraction: ExtractedDocument): void {
    const docId = extraction.documentId;
    this.documents = this.documents.map((d) => (d.id === docId ? { ...d, extraction } : d));
    this.emit();
    const version = (this.extractionVersion.get(docId) ?? 0) + 1;
    this.extractionVersion.set(docId, version);
    clearTimeout(this.extractionTimers.get(docId));
    this.extractionTimers.set(
      docId,
      setTimeout(async () => {
        try {
          const doc = await request<DocumentInfo>(`/documents/${docId}/extraction`, {
            method: 'PUT',
            body: JSON.stringify(extraction),
          });
          if (this.extractionVersion.get(docId) === version) {
            this.documents = this.documents.map((d) => (d.id === docId ? doc : d));
            this.emit();
            void this.refresh();
          }
        } catch (e) {
          this.notify('error', e instanceof Error ? e.message : String(e));
        }
      }, 700)
    );
  }

  /** Valide l'extraction (envoyée avec la demande) et crée la facture « en attente de validation ». */
  async createInvoiceFromExtraction(extraction: ExtractedDocument): Promise<Invoice | undefined> {
    clearTimeout(this.extractionTimers.get(extraction.documentId));
    this.extractionVersion.set(extraction.documentId, (this.extractionVersion.get(extraction.documentId) ?? 0) + 1);
    return this.run(() => request<Invoice>(`/documents/${extraction.documentId}/invoice`, json({ extraction })));
  }

  // -- factures ---------------------------------------------------------------------
  async createInvoice(draft: Partial<Invoice> = {}): Promise<Invoice | undefined> {
    return this.run(() => request<Invoice>('/invoices', json(draft)));
  }

  /** Enregistre une facture existante (repasse en attente de validation) ou en crée une. */
  async saveInvoiceDraft(
    draft: Omit<Invoice, 'totals'> & { totals?: Invoice['totals'] }
  ): Promise<Invoice | undefined> {
    const body = {
      objet: draft.objet,
      dateFacture: draft.dateFacture,
      dateEcheance: draft.dateEcheance,
      conditionsPaiement: draft.conditionsPaiement ?? '',
      clientNom: draft.clientNom,
      fournisseurNom: draft.fournisseurNom,
      items: draft.items.map((it: InvoiceItem) => ({ ...it })),
    };
    if (this.getInvoice(draft.id)) {
      return this.run(() =>
        request<Invoice>(`/invoices/${draft.id}`, {
          method: 'PUT',
          body: JSON.stringify({ ...body, version: draft.version }),
        })
      );
    }
    return this.createInvoice(body);
  }

  // Chaque décision envoie la version affichée : si quelqu'un a modifié la facture entre-temps,
  // le serveur refuse (validations concurrentes) au lieu d'approuver un contenu que l'on n'a pas vu.
  approveInvoice(invoice: Invoice) {
    return this.run(() => request<Invoice>(`/invoices/${invoice.id}/approve`, json({ version: invoice.version })));
  }

  async emitInvoice(invoice: Invoice, canal: Canal) {
    const inv = await this.run(() =>
      request<Invoice>(`/invoices/${invoice.id}/emit`, json({ version: invoice.version, canal }))
    );
    if (inv?.emission) {
      this.notify('info', `${inv.numero} émise (simulation) par ${inv.emission.canalLibelle} à ${inv.emission.destinataire}. Aucun envoi réel.`);
    }
    return inv;
  }

  rejectInvoice(invoice: Invoice, motif: string) {
    return this.run(() => request<Invoice>(`/invoices/${invoice.id}/reject`, json({ motif, version: invoice.version })));
  }

  recordPayment(id: string, mode: ModePaiement, reference?: string) {
    return this.run(() =>
      request<Invoice>(`/invoices/${id}/payment`, json({ date: null, mode, reference: reference || null }))
    );
  }

  /** Bon de livraison (PDF) : les quantités livrées sont comparées aux quantités facturées par le serveur. */
  uploadDelivery(invoice: Invoice, file: File) {
    const form = new FormData();
    form.append('file', file);
    return this.run(() =>
      request<Invoice>(`/invoices/${invoice.id}/delivery?version=${invoice.version}`, { method: 'POST', body: form })
    );
  }

  setDeliveredQuantities(invoice: Invoice, lignes: Array<{ index: number; quantiteLivree: number }>) {
    return this.run(() =>
      request<Invoice>(`/invoices/${invoice.id}/delivery`, {
        method: 'PUT',
        body: JSON.stringify({ lignes, version: invoice.version }),
      })
    );
  }

  deliveryFileUrl(invoice: Invoice): string {
    return `${API_URL}/invoices/${invoice.id}/delivery/file?v=${encodeURIComponent(invoice.livraison?.fichier ?? '')}`;
  }

  /** Facture rectificative (brouillon) liée à une facture émise corrigée par avoir. */
  async createRectificative(invoiceId: string): Promise<Invoice | undefined> {
    const inv = await this.run(() => request<Invoice>(`/invoices/${invoiceId}/rectificative`, { method: 'POST' }));
    if (inv) this.notify('info', `Facture rectificative ${inv.numero} créée en brouillon : complétez-la puis soumettez-la à validation.`);
    return inv;
  }

  /** Avoirs déjà émis sur une facture (documents complets, pour calculer le restant par ligne). */
  creditNotesOf(invoiceId: string): Invoice[] {
    return this.invoices.filter((i) => i.typeDocument === 'avoir' && i.avoirDe === invoiceId);
  }

  /**
   * Établit et émet (simulation) un avoir. lignes = null : avoir total.
   * La clé d'idempotence, créée à l'ouverture du formulaire, évite un second avoir en cas de double clic.
   */
  async createCreditNote(
    invoiceId: string,
    lignes: Array<{ ligneId: string; quantite: number }> | null,
    motif: string,
    cleIdempotence: string
  ): Promise<Invoice | undefined> {
    const avoir = await this.run(() =>
      request<Invoice>(`/invoices/${invoiceId}/credit-note`, json({ motif, lignes, cleIdempotence }))
    );
    if (avoir) this.notify('info', `Avoir ${avoir.numero} émis (simulation) et journalisé.`);
    return avoir;
  }

  // -- anomalies, référentiels, relances ----------------------------------------------
  setAnomalieStatut(id: string, statut: Anomalie['statut']) {
    return this.run(() => request<Anomalie>(`/anomalies/${id}/status`, json({ statut })));
  }

  savePartner(partner: Omit<Partner, 'id'> & { id?: string }) {
    return this.run(() => request<Partner>('/partners', json(partner)));
  }

  togglePartnerActif(id: string) {
    return this.run(() => request<Partner>(`/partners/${id}/toggle`, { method: 'POST' }));
  }

  saveProduct(product: Omit<Product, 'id'> & { id?: string }) {
    return this.run(() => request<Product>('/products', json(product)));
  }

  toggleProductActif(id: string) {
    return this.run(() => request<Product>(`/products/${id}/toggle`, { method: 'POST' }));
  }

  async approveReminder(invoiceId: string, texte: string) {
    const r = await this.run(() => request<Reminder>(`/reminders/${invoiceId}/approve`, json({ texte })));
    if (r) this.notify('info', `Relance niveau ${r.niveau} approuvée pour ${r.numero} et journalisée (envoi simulé).`);
    return r;
  }
}

export function compterIncoherences(extraction: ExtractedDocument): number {
  let count = 0;
  const fields: Array<ExtractedField<unknown>> = [
    extraction.numeroFacture,
    extraction.dateFacture,
    extraction.dateEcheance,
    extraction.client,
    extraction.fournisseur,
    extraction.totalHTOcr,
    extraction.totalTVAOcr,
    extraction.totalTTCOcr,
  ];
  for (const f of fields) if (f.confidence !== 'valide') count += 1;
  if (extraction.conditionsPaiement && extraction.conditionsPaiement.confidence !== 'valide') count += 1;
  for (const item of extraction.items) {
    for (const f of [item.designation, item.quantite, item.prixUnitaire, item.tva, item.remise]) {
      if (f && f.confidence !== 'valide') count += 1;
    }
  }
  return count;
}

export const api = new ApiStore();
