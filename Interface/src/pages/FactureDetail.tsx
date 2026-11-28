import { useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  BadgeCheck,
  Ban,
  CircleDollarSign,
  Download,
  FilePlus2,
  FileText,
  FileWarning,
  MessageSquareText,
  Pencil,
  Plus,
  Printer,
  ReceiptText,
  Send,
  Trash2,
  Truck,
  Undo2,
  X,
} from 'lucide-react';
import { StatutBadge } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { computeTotals, ligneHT } from '@/lib/calculations';
import { formatMontant, formatDate, formatNombre } from '@/lib/format';
import { STATUT_LABELS, STATUT_STYLES } from '@/lib/labels';
import type { Canal, Invoice, InvoiceItem, ModePaiement } from '@/types/models';

function nouvelleCle(): string {
  return typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

const CANAUX: Array<{ value: Canal; label: string }> = [
  { value: 'courriel', label: 'Courriel' },
  { value: 'sms', label: 'SMS' },
  { value: 'whatsapp', label: 'WhatsApp' },
];

const MODES: Array<{ value: ModePaiement; label: string }> = [
  { value: 'virement', label: 'Virement' },
  { value: 'mobile_money', label: 'Mobile money (fictif)' },
  { value: 'especes', label: 'Espèces' },
  { value: 'cheque', label: 'Chèque' },
];

/**
 * Formulaire d'avoir : choix des quantités à créditer par ligne (plafonnées au restant),
 * motif obligatoire, aperçu des montants. Le serveur revérifie tout et attribue le numéro AV-….
 */
function AvoirPanel({ invoice, onClose }: { invoice: Invoice; onClose: () => void }) {
  const navigate = useNavigate();
  const avoirs = useSyncStore(() => api.creditNotesOf(invoice.id));
  const [cle] = useState(nouvelleCle);
  const [qty, setQty] = useState<Record<string, number>>({});
  const [motif, setMotif] = useState('');
  const [busy, setBusy] = useState(false);

  const restant = useMemo(() => {
    const r: Record<string, number> = {};
    for (const it of invoice.items) r[it.id] = it.quantite;
    for (const a of avoirs) {
      for (const it of a.items) if (it.ligneOrigine && it.ligneOrigine in r) r[it.ligneOrigine] += it.quantite;
    }
    return r;
  }, [invoice.items, avoirs]);

  const choisies = invoice.items.filter((it) => (qty[it.id] ?? 0) > 0);
  const apercu = computeTotals(choisies.map((it) => ({ ...it, quantite: -qty[it.id] })));
  const depasse = invoice.items.some((it) => (qty[it.id] ?? 0) > restant[it.id]);
  const possible = choisies.length > 0 && !depasse && motif.trim().length > 0 && !busy;

  const toutCrediter = () =>
    setQty(Object.fromEntries(invoice.items.map((it) => [it.id, Math.max(0, restant[it.id])])));

  const emettre = async () => {
    setBusy(true);
    const avoir = await api.createCreditNote(
      invoice.id,
      choisies.map((it) => ({ ligneId: it.id, quantite: qty[it.id] })),
      motif.trim(),
      cle
    );
    setBusy(false);
    if (avoir) {
      onClose();
      navigate(`/factures/${avoir.id}`);
    }
  };

  return (
    <div className="mt-4 rounded-xl border border-teal-100 bg-teal-50/40 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-display font-bold text-navy-900">Établir un avoir sur {invoice.numero}</h3>
        <button className="btn-ghost px-2 py-1 text-xs" onClick={toutCrediter}>Tout créditer (avoir total)</button>
      </div>
      <p className="mt-1 text-xs text-navy-500">
        La facture émise reste inchangée. L'avoir est un document distinct, numéroté et journalisé, qui annule tout ou partie des lignes
        (remise d'origine comprise).
      </p>
      <div className="mt-3 overflow-x-auto rounded-lg border border-navy-100 bg-white">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-navy-100 bg-navy-50/50">
              <th className="table-head">Désignation</th>
              <th className="table-head text-right">Facturé</th>
              <th className="table-head text-right">Restant</th>
              <th className="table-head text-right">À créditer</th>
            </tr>
          </thead>
          <tbody>
            {invoice.items.map((it) => {
              const trop = (qty[it.id] ?? 0) > restant[it.id];
              return (
                <tr key={it.id} className="border-b border-navy-50 last:border-0">
                  <td className="px-4 py-2 text-navy-800">{it.designation}</td>
                  <td className="px-4 py-2 text-right tabular-nums">{it.quantite}</td>
                  <td className="px-4 py-2 text-right tabular-nums">{restant[it.id]}</td>
                  <td className="px-4 py-2 text-right">
                    <input
                      type="number"
                      min={0}
                      max={restant[it.id]}
                      disabled={restant[it.id] <= 0}
                      className={`input w-24 text-right ${trop ? 'border-danger-500 bg-danger-50/40' : ''}`}
                      value={qty[it.id] ?? 0}
                      onChange={(e) => setQty({ ...qty, [it.id]: Math.max(0, Number(e.target.value) || 0) })}
                    />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {depasse && <p className="mt-2 text-xs text-danger-600">Une quantité dépasse le restant à créditer.</p>}
      <label className="label mt-3">Motif (obligatoire)</label>
      <input
        className="input"
        value={motif}
        onChange={(e) => setMotif(e.target.value)}
        placeholder="Ex. : 2 ordinateurs retournés, erreur de prix, commande annulée…"
      />
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-navy-600">
          Aperçu : HT <b className="tabular-nums">{formatMontant(apercu.totalHT)}</b> · TVA{' '}
          <b className="tabular-nums">{formatMontant(apercu.totalTVA)}</b> · TTC{' '}
          <b className="tabular-nums text-danger-600">{formatMontant(apercu.totalTTC)}</b>
        </p>
        <div className="flex gap-2">
          <button className="btn-ghost" onClick={onClose}>Annuler</button>
          <button className="btn-primary" disabled={!possible} onClick={emettre}>
            <ReceiptText size={15} /> {busy ? 'Émission…' : "Émettre l'avoir (simulé)"}
          </button>
        </div>
      </div>
    </div>
  );
}

/**
 * Bon de livraison : import du PDF, comparaison quantité facturée / livrée par article.
 * Un écart crée une anomalie majeure qui bloque l'approbation jusqu'à résolution (correction ou justification).
 */
function LivraisonPanel({ invoice, modifiable }: { invoice: Invoice; modifiable: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [edit, setEdit] = useState(false);
  const [qty, setQty] = useState<Record<number, number>>({});
  const bl = invoice.livraison;

  const lignes = (bl?.lignes ?? []).map((ln, index) => {
    const facture = invoice.items.find(
      (it) =>
        (it.reference && ln.reference && it.reference.toUpperCase() === ln.reference.toUpperCase()) ||
        (it.designation && ln.designation && it.designation.trim().toLowerCase() === ln.designation.trim().toLowerCase())
    );
    return { ln, index, facture };
  });

  const enregistrer = async () => {
    const changes = Object.entries(qty).map(([index, quantiteLivree]) => ({ index: Number(index), quantiteLivree }));
    if (changes.length) await api.setDeliveredQuantities(invoice, changes);
    setEdit(false);
    setQty({});
  };

  return (
    <div className="mt-6 rounded-xl border border-navy-100 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 font-display text-sm font-bold text-navy-900">
          <Truck size={16} /> Bon de livraison {bl?.numero ? `— ${bl.numero}` : ''}
        </h3>
        <div className="flex flex-wrap gap-2">
          {bl?.fichier && (
            <a className="btn-ghost px-2 py-1 text-xs" href={api.deliveryFileUrl(invoice)} target="_blank" rel="noreferrer">
              <FileText size={13} /> Voir le PDF
            </a>
          )}
          {modifiable && bl && !edit && (
            <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setEdit(true)}>
              <Pencil size={13} /> Corriger les quantités livrées
            </button>
          )}
          {modifiable && (
            <>
              <input
                ref={input}
                type="file"
                accept="application/pdf"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) void api.uploadDelivery(invoice, f);
                  e.target.value = '';
                }}
              />
              <button className="btn-outline px-3 py-1.5 text-xs" onClick={() => input.current?.click()}>
                <Truck size={13} /> {bl ? 'Remplacer le bon' : 'Rattacher un bon de livraison (PDF)'}
              </button>
            </>
          )}
        </div>
      </div>
      {!bl ? (
        <p className="mt-2 text-xs text-navy-500">
          Aucun bon de livraison rattaché. Quand il est fourni, chaque quantité facturée est comparée à la quantité livrée ;
          un écart bloque l'approbation jusqu'à résolution.
        </p>
      ) : (
        <>
          <p className="mt-1 text-xs text-navy-500">
            {bl.clientNom && `Client : ${bl.clientNom}`}
            {bl.date && ` · livré le ${formatDate(bl.date)}`}
            {bl.commande && ` · commande ${bl.commande}`}
          </p>
          <div className="mt-3 overflow-x-auto rounded-lg border border-navy-100">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100 bg-navy-50/50">
                  <th className="table-head">Article</th>
                  <th className="table-head text-right">Commandé (BL)</th>
                  <th className="table-head text-right">Facturé</th>
                  <th className="table-head text-right">Livré</th>
                  <th className="table-head">Contrôle</th>
                </tr>
              </thead>
              <tbody>
                {lignes.map(({ ln, index, facture }) => {
                  const livre = qty[index] ?? ln.quantiteLivree;
                  const ok = facture && livre === facture.quantite;
                  return (
                    <tr key={index} className="border-b border-navy-50 last:border-0">
                      <td className="px-4 py-2">
                        <p className="text-navy-800">{ln.designation ?? ln.reference}</p>
                        {ln.source && <p className="text-[11px] text-navy-400">Source : « {ln.source} »{ln.corrigee ? ' — corrigé à la main' : ''}</p>}
                      </td>
                      <td className="px-4 py-2 text-right tabular-nums">{ln.quantiteCommandee ?? '—'}</td>
                      <td className="px-4 py-2 text-right tabular-nums">{facture ? facture.quantite : '—'}</td>
                      <td className="px-4 py-2 text-right">
                        {edit ? (
                          <input
                            type="number"
                            min={0}
                            className="input w-20 text-right"
                            value={livre ?? 0}
                            onChange={(e) => setQty({ ...qty, [index]: Math.max(0, Number(e.target.value) || 0) })}
                          />
                        ) : (
                          <span className="tabular-nums">{livre ?? '—'}</span>
                        )}
                      </td>
                      <td className="px-4 py-2">
                        {!facture ? (
                          <span className="badge bg-warning-50 text-warning-700">Livré, non facturé</span>
                        ) : ok ? (
                          <span className="badge bg-success-50 text-success-700">Conforme</span>
                        ) : (
                          <span className="badge bg-danger-50 text-danger-600">Écart : bloque l'approbation</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {edit && (
            <div className="mt-3 flex justify-end gap-2">
              <button className="btn-ghost" onClick={() => { setEdit(false); setQty({}); }}>Annuler</button>
              <button className="btn-accent" onClick={enregistrer}>Enregistrer (journalisé)</button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default function FactureDetail() {
  const { factureId = '' } = useParams();
  const navigate = useNavigate();
  const invoice = useSyncStore(() => api.getInvoice(factureId));
  const user = useSyncStore(() => api.user);
  const [busy, setBusy] = useState(false);
  const [showAvoir, setShowAvoir] = useState(false);
  const [edit, setEdit] = useState(false);
  const [showPdf, setShowPdf] = useState(false);
  const [motifRejet, setMotifRejet] = useState('');
  const [showRejet, setShowRejet] = useState(false);
  const [draftState, setDraft] = useState<Invoice | null>(null);
  const [canal, setCanal] = useState<Canal>('whatsapp');
  const [mode, setMode] = useState<ModePaiement>('mobile_money');

  if (!invoice) {
    return (
      <div className="space-y-4">
        <Link to="/factures" className="btn-ghost"><ArrowLeft size={16} /> Retour aux factures</Link>
        <p className="text-sm text-navy-500">Facture introuvable.</p>
      </div>
    );
  }

  const peutSaisir = !!user && api.can('saisie');
  const peutApprouver = !!user && api.can('approbation');

  /** Copie de travail pendant l'édition (la facture serveur tant qu'aucune édition n'est commencée). */
  const draft: Invoice = draftState ?? invoice;
  const patchItems = (f: (items: InvoiceItem[]) => InvoiceItem[]) =>
    setDraft((d) => {
      const base = d ?? invoice;
      return { ...base, items: f(base.items) };
    });

  const draftItems = edit ? draft.items : invoice.items;

  const startEdit = () => {
    setDraft(JSON.parse(JSON.stringify(invoice)));
    setEdit(true);
  };

  /** Exécute une action serveur en bloquant les doubles clics côté interface (le serveur est de toute façon idempotent). */
  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      return await fn();
    } finally {
      setBusy(false);
    }
  };

  const saveEdit = async () => {
    const saved = await act(() => api.saveInvoiceDraft(draft));
    if (saved) {
      setEdit(false);
      setDraft(null);
    }
  };

  const updateItem = (id: string, key: keyof InvoiceItem, value: string | number) =>
    patchItems((items) => items.map((it) => (it.id === id ? { ...it, [key]: value } : it)));

  const removeItem = (id: string) => patchItems((items) => items.filter((it) => it.id !== id));

  const addItem = () =>
    patchItems((items) => [
      ...items,
      { id: `it-new-${Date.now()}`, designation: '', quantite: 1, prixUnitaire: 0, tva: 18, remise: 0 },
    ]);

  const approbationPossible = invoice.statut === 'en_attente_validation';
  const approuver = () => act(() => api.approveInvoice(invoice));
  const emettre = () => act(() => api.emitInvoice(invoice, canal));
  const payer = () => act(() => api.recordPayment(invoice.id, mode));
  const rectifier = async () => {
    const r = (await act(() => api.createRectificative(invoice.id))) as Invoice | undefined;
    if (r) navigate(`/factures/${r.id}`);
  };

  const rejeter = async () => {
    const done = await act(() => api.rejectInvoice(invoice, motifRejet));
    if (done) {
      setShowRejet(false);
      setMotifRejet('');
    }
  };

  const telecharger = () => {
    const lignes = invoice.items
      .map((it) => `${it.designation};${it.quantite};${it.prixUnitaire};${it.remise ?? 0};${it.tva}`)
      .join('\n');
    const csv = `Numero;Objet;Client;Fournisseur;Date;Echeance;Conditions;TotalHT;TotalTVA;TotalTTC\n` +
      `${invoice.numero};${invoice.objet};${invoice.clientNom};${invoice.fournisseurNom};${invoice.dateFacture};${invoice.dateEcheance};${invoice.conditionsPaiement ?? ''};${invoice.totals.totalHT};${invoice.totals.totalTVA};${invoice.totals.totalTTC}\n\nLignes\nDesignation;Quantite;PrixUnitaire;RemisePct;TVA\n${lignes}`;
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${invoice.numero}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const totauxApercu = edit ? computeTotals(draftItems) : invoice.totals;
  const pdfUrl = api.invoicePdfUrl(invoice);
  const estAvoir = invoice.typeDocument === 'avoir';
  const resteDu = invoice.resteDu ?? invoice.totals.totalTTC;
  const avoirPossible = invoice.statut === 'emise' && !estAvoir && resteDu > 0;
  const modifiable = invoice.statut !== 'emise' && invoice.statut !== 'rejetee' && !estAvoir;
  const rectificativePossible =
    invoice.statut === 'emise' && !estAvoir && (invoice.avoirs?.length ?? 0) > 0 && (invoice.rectifieePar?.length ?? 0) === 0;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/factures" className="btn-ghost"><ArrowLeft size={16} /> Retour aux factures</Link>
        <div className="flex flex-wrap items-center gap-2">
          <button className="btn-outline" onClick={() => setShowPdf(!showPdf)}>
            <FileText size={15} /> {showPdf ? 'Masquer' : 'Aperçu PDF'}
          </button>
          <a className="btn-outline" href={pdfUrl} download={`${invoice.numero}.pdf`}><Download size={15} /> PDF</a>
          <button className="btn-outline" onClick={telecharger}><Download size={15} /> CSV</button>
          <button className="btn-outline" onClick={() => window.print()}><Printer size={15} /> Imprimer</button>
        </div>
      </div>

      <div className="card p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-3">
              <h1 className="font-display text-2xl font-bold tracking-tight text-navy-900">{invoice.numero}</h1>
              {estAvoir && <span className="badge bg-teal-50 text-teal-700"><Undo2 size={12} /> Avoir</span>}
              {invoice.rectifie && <span className="badge bg-navy-100 text-navy-700"><FilePlus2 size={12} /> Rectificative</span>}
              <StatutBadge statut={invoice.statut} label={STATUT_LABELS[invoice.statut]} style={STATUT_STYLES[invoice.statut]} />
              {invoice.anomalieCount > 0 && invoice.statut !== 'rejetee' && invoice.statut !== 'emise' && (
                <Link to="/anomalies" className="badge bg-danger-50 text-danger-600 hover:underline">
                  <FileWarning size={12} /> {invoice.anomalieCount} anomalie{invoice.anomalieCount > 1 ? 's' : ''} à examiner
                </Link>
              )}
              {invoice.datePaiement && (
                <span className="badge bg-success-50 text-success-700">
                  Payée le {formatDate(invoice.datePaiement)}
                  {invoice.paiement && ` — ${invoice.paiement.modeLibelle}${invoice.paiement.reference ? ` (réf. ${invoice.paiement.reference}${invoice.paiement.referenceFictive ? ', fictive' : ''})` : ''}`}
                </span>
              )}
              <span className="badge bg-navy-50 text-navy-500" title="Chaque décision porte sur cette version">v{invoice.version}</span>
            </div>
            <p className="mt-1 text-sm text-navy-500">{invoice.objet}</p>
            {estAvoir ? (
              <p className="mt-1 text-xs text-navy-500">
                Avoir sur la facture{' '}
                {invoice.avoirDe ? (
                  <Link to={`/factures/${invoice.avoirDe}`} className="font-semibold text-teal-600 hover:underline">
                    {invoice.avoirDeNumero}
                  </Link>
                ) : invoice.avoirDeNumero}
                {invoice.dateEmission && ` — émis le ${formatDate(invoice.dateEmission)}`} — motif : {invoice.motif}
              </p>
            ) : (
              <p className="mt-1 text-xs text-navy-400">
                {invoice.statut === 'emise'
                  ? `Numéro définitif attribué à l'émission${invoice.numeroProvisoire ? ` (ex-${invoice.numeroProvisoire})` : ''}${invoice.dateEmission ? ` le ${formatDate(invoice.dateEmission)}` : ''}.`
                  : 'Numéro provisoire : le numéro définitif est attribué au moment de l’émission.'}
                {invoice.refSource && ` Réf. document source : ${invoice.refSource}.`}
              </p>
            )}
            {invoice.rectifie && (
              <p className="mt-1 text-xs text-navy-500">
                Rectifie la facture{' '}
                <Link to={`/factures/${invoice.rectifie}`} className="font-semibold text-teal-600 hover:underline">{invoice.rectifieNumero}</Link>
                {invoice.avoirsLies?.length ? ` (annulée par ${invoice.avoirsLies.join(', ')})` : ''}.
              </p>
            )}
            {invoice.rectifieePar && invoice.rectifieePar.length > 0 && (
              <p className="mt-1 text-xs text-navy-500">
                Rectifiée par{' '}
                {invoice.rectifieePar.map((r) => (
                  <Link key={r.id} to={`/factures/${r.id}`} className="font-semibold text-teal-600 hover:underline">{r.numero}</Link>
                ))}
                .
              </p>
            )}
          </div>

          {/* Cycle de validation : approbation humaine obligatoire avant émission ; boutons selon le rôle */}
          <div className="flex flex-wrap items-center gap-2">
            {!edit && modifiable && peutSaisir && (
              <button className="btn-outline" onClick={startEdit}><Pencil size={15} /> Modifier</button>
            )}
            {approbationPossible && !edit && peutApprouver && (
              <button className="btn-accent" disabled={busy} onClick={approuver}><BadgeCheck size={15} /> Approuver</button>
            )}
            {invoice.statut === 'approuvee' && !edit && peutApprouver && (
              <span className="flex items-center gap-2">
                <select className="input w-36" value={canal} onChange={(e) => setCanal(e.target.value as Canal)} title="Canal d'envoi simulé">
                  {CANAUX.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
                </select>
                <button className="btn-primary" disabled={busy} onClick={emettre}><Send size={15} /> Émettre (simulé)</button>
              </span>
            )}
            {approbationPossible && !edit && peutApprouver && (
              <button className="btn-danger" disabled={busy} onClick={() => setShowRejet(!showRejet)}><Ban size={15} /> Rejeter</button>
            )}
            {invoice.statut === 'emise' && !estAvoir && !invoice.datePaiement && resteDu > 0 && peutSaisir && (
              <span className="flex items-center gap-2">
                <select className="input w-56" value={mode} onChange={(e) => setMode(e.target.value as ModePaiement)} title="Mode de règlement simulé">
                  {MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select>
                <button className="btn-outline" disabled={busy} onClick={payer}><CircleDollarSign size={15} /> Marquer payée</button>
              </span>
            )}
            {avoirPossible && peutApprouver && (
              <button className="btn-outline" onClick={() => setShowAvoir(!showAvoir)}>
                <Undo2 size={15} /> {showAvoir ? 'Fermer l’avoir' : 'Établir un avoir'}
              </button>
            )}
            {rectificativePossible && peutApprouver && (
              <button className="btn-outline" disabled={busy} onClick={rectifier}>
                <FilePlus2 size={15} /> Facture rectificative
              </button>
            )}
            {invoice.statut === 'emise' && (
              <span className="badge bg-navy-50 text-navy-500">{estAvoir ? 'Avoir émis' : 'Facture émise'} — verrouillé{estAvoir ? '' : 'e'}</span>
            )}
            {user?.role === 'lecture' && <span className="badge bg-navy-50 text-navy-500">Lecture seule</span>}
          </div>
        </div>

        {showAvoir && avoirPossible && <AvoirPanel invoice={invoice} onClose={() => setShowAvoir(false)} />}

        {showRejet && approbationPossible && (
          <div className="mt-4 rounded-xl border border-danger-100 bg-danger-50 p-4">
            <label className="label text-danger-700">Motif du rejet (optionnel)</label>
            <div className="flex gap-2">
              <input className="input flex-1" value={motifRejet} onChange={(e) => setMotifRejet(e.target.value)} placeholder="Ex. : montant non conforme au bon de commande" />
              <button className="btn-danger" disabled={busy} onClick={rejeter}><X size={15} /> Confirmer le rejet</button>
            </div>
          </div>
        )}

        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-5">
          <div>
            <p className="label">Client</p>
            {edit ? (
              <input className="input" value={draft.clientNom} onChange={(e) => setDraft({ ...draft, clientNom: e.target.value })} />
            ) : (
              <p className="text-sm font-medium text-navy-800">{invoice.clientNom || '—'}</p>
            )}
          </div>
          <div>
            <p className="label">Fournisseur</p>
            {edit ? (
              <input className="input" value={draft.fournisseurNom} onChange={(e) => setDraft({ ...draft, fournisseurNom: e.target.value })} />
            ) : (
              <p className="text-sm font-medium text-navy-800">{invoice.fournisseurNom || '—'}</p>
            )}
          </div>
          <div>
            <p className="label">Date de facture</p>
            {edit ? (
              <input type="date" className="input" value={draft.dateFacture} onChange={(e) => setDraft({ ...draft, dateFacture: e.target.value })} />
            ) : (
              <p className="text-sm font-medium text-navy-800">{formatDate(invoice.dateFacture)}</p>
            )}
          </div>
          <div>
            <p className="label">Échéance</p>
            {edit ? (
              <input type="date" className="input" value={draft.dateEcheance} onChange={(e) => setDraft({ ...draft, dateEcheance: e.target.value })} />
            ) : (
              <p className="text-sm font-medium text-navy-800">{formatDate(invoice.dateEcheance)}</p>
            )}
          </div>
          <div>
            <p className="label">Conditions de paiement</p>
            {edit ? (
              <input className="input" placeholder="Ex. : 30 jours fin de mois" value={draft.conditionsPaiement ?? ''} onChange={(e) => setDraft({ ...draft, conditionsPaiement: e.target.value })} />
            ) : (
              <p className="text-sm font-medium text-navy-800">{invoice.conditionsPaiement || '—'}</p>
            )}
          </div>
        </div>

        <div className="mt-6 overflow-x-auto rounded-xl border border-navy-100">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-navy-100 bg-navy-50/50">
                <th className="table-head">Désignation</th>
                <th className="table-head text-right">Qté</th>
                <th className="table-head text-right">Prix unitaire</th>
                <th className="table-head text-right">Remise %</th>
                <th className="table-head text-right">TVA %</th>
                <th className="table-head text-right">Total HT</th>
                {edit && <th className="table-head" />}
              </tr>
            </thead>
            <tbody>
              {(edit ? draft.items : invoice.items).map((it) => (
                <tr key={it.id} className="border-b border-navy-50 last:border-0">
                  <td className="px-4 py-2.5">
                    {edit ? (
                      <input className="input" value={it.designation} onChange={(e) => updateItem(it.id, 'designation', e.target.value)} />
                    ) : (
                      <span className="font-medium text-navy-800">{it.designation || '—'}</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    {edit ? (
                      <input type="number" className="input w-20 text-right" value={it.quantite} onChange={(e) => updateItem(it.id, 'quantite', Number(e.target.value) || 0)} />
                    ) : (
                      <span className="tabular-nums">{it.quantite}</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    {edit ? (
                      <input type="number" className="input w-32 text-right" value={it.prixUnitaire} onChange={(e) => updateItem(it.id, 'prixUnitaire', Number(e.target.value) || 0)} />
                    ) : (
                      <span className="tabular-nums">{formatNombre(it.prixUnitaire, 0)}</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    {edit ? (
                      <input type="number" min={0} max={99} className="input w-20 text-right" value={it.remise ?? 0} onChange={(e) => updateItem(it.id, 'remise', Number(e.target.value) || 0)} />
                    ) : (
                      <span className="tabular-nums">{it.remise ? `${it.remise} %` : '—'}</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    {edit ? (
                      <input type="number" className="input w-20 text-right" value={it.tva} onChange={(e) => updateItem(it.id, 'tva', Number(e.target.value) || 0)} />
                    ) : (
                      <span className="tabular-nums">{it.tva} %</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5 text-right font-medium tabular-nums text-navy-800">
                    {formatMontant(ligneHT(it))}
                  </td>
                  {edit && (
                    <td className="px-2">
                      <button className="rounded-lg p-1.5 text-navy-300 hover:bg-danger-50 hover:text-danger-500" onClick={() => removeItem(it.id)}>
                        <Trash2 size={14} />
                      </button>
                    </td>
                  )}
                </tr>
              ))}
              {(edit ? draft.items : invoice.items).length === 0 && (
                <tr><td colSpan={7} className="px-4 py-6 text-center text-sm text-navy-300">Aucune ligne d'article</td></tr>
              )}
            </tbody>
          </table>
        </div>

        {edit && (
          <div className="mt-3 flex flex-wrap gap-2">
            <button className="btn-outline" onClick={addItem}><Plus size={15} /> Ajouter une ligne</button>
          </div>
        )}

        <div className="mt-6 ml-auto max-w-xs space-y-2">
          {(totauxApercu.totalRemise ?? 0) !== 0 && (
            <div className="flex justify-between text-sm text-navy-500">
              <span>dont remises</span><span className="tabular-nums">− {formatMontant(Math.abs(totauxApercu.totalRemise ?? 0))}</span>
            </div>
          )}
          <div className="flex justify-between text-sm text-navy-600">
            <span>Total HT</span><span className="font-medium tabular-nums">{formatMontant(totauxApercu.totalHT)}</span>
          </div>
          <div className="flex justify-between text-sm text-navy-600">
            <span>TVA</span><span className="font-medium tabular-nums">{formatMontant(totauxApercu.totalTVA)}</span>
          </div>
          <div className="flex justify-between border-t border-navy-100 pt-2">
            <span className="font-display font-bold text-navy-900">Total TTC</span>
            <span className="font-display text-lg font-bold tabular-nums text-navy-900">{formatMontant(totauxApercu.totalTTC)}</span>
          </div>
          {!edit && invoice.avoirs && invoice.avoirs.length > 0 && (
            <>
              <div className="flex justify-between text-sm text-teal-700">
                <span>Avoirs émis</span>
                <span className="font-medium tabular-nums">− {formatMontant(invoice.montantCredite ?? 0)}</span>
              </div>
              <div className="flex justify-between border-t border-navy-100 pt-2">
                <span className="font-semibold text-navy-800">Reste dû</span>
                <span className="font-bold tabular-nums text-navy-900">{formatMontant(resteDu)}</span>
              </div>
            </>
          )}
        </div>

        {!edit && invoice.emission && (
          <div className="mt-6 rounded-xl border border-navy-100 p-4">
            <h3 className="flex items-center gap-2 font-display text-sm font-bold text-navy-900">
              <MessageSquareText size={16} /> Envoi simulé par {invoice.emission.canalLibelle} — {invoice.emission.destinataire}
            </h3>
            <p className="mt-2 rounded-lg bg-navy-50 px-3 py-2 text-sm text-navy-700">{invoice.emission.message}</p>
            <p className="mt-2 text-xs text-warning-700">
              Référence mobile money {invoice.emission.referencePaiement} : fictive, aucune demande de paiement réelle. Aucun message n'a quitté le poste.
            </p>
          </div>
        )}

        {!edit && invoice.avoirs && invoice.avoirs.length > 0 && (
          <div className="mt-6 rounded-xl border border-navy-100 p-4">
            <h3 className="font-display text-sm font-bold text-navy-900">Avoirs liés à cette facture</h3>
            <ul className="mt-2 space-y-1.5 text-sm">
              {invoice.avoirs.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-2">
                  <span>
                    <Link to={`/factures/${a.id}`} className="font-semibold text-teal-600 hover:underline">{a.numero}</Link>
                    <span className="text-navy-500"> — {formatDate(a.date)} — {a.motif}</span>
                  </span>
                  <span className="tabular-nums text-navy-700">{formatMontant(a.totalTTC)}</span>
                </li>
              ))}
            </ul>
            {rectificativePossible && (
              <p className="mt-2 text-xs text-navy-500">
                Si la facture doit être refaite (client, prix ou lignes erronés), créez une facture rectificative liée : elle suivra le circuit normal de contrôle et d'approbation.
              </p>
            )}
          </div>
        )}

        {!edit && !estAvoir && (modifiable || invoice.livraison) && (
          <LivraisonPanel invoice={invoice} modifiable={modifiable && peutSaisir} />
        )}

        {edit && (
          <div className="mt-6 flex flex-wrap justify-end gap-2 border-t border-navy-100 pt-4">
            <button className="btn-ghost" onClick={() => { setEdit(false); setDraft(null); }}>Annuler</button>
            <button className="btn-accent" disabled={busy} onClick={saveEdit}>Enregistrer et soumettre à validation</button>
          </div>
        )}

        {invoice.statut === 'en_attente_validation' && !edit && (
          <p className="mt-4 rounded-lg bg-warning-50 px-3 py-2 text-xs text-warning-700">
            Cette facture attend une approbation humaine (rôle « approbation »). Le serveur recontrôle la facture au moment de
            l'approbation et la refuse tant qu'une anomalie critique ou majeure n'a pas été traitée, ou si elle a été modifiée
            entre-temps par quelqu'un d'autre.
          </p>
        )}
        {invoice.statut === 'approuvee' && !edit && (
          <p className="mt-4 rounded-lg bg-success-50 px-3 py-2 text-xs text-success-700">
            Approuvée. Toute modification annule l'approbation. L'émission attribue le numéro définitif (une seule fois, même en cas de double clic) et simule l'envoi sur le canal choisi.
          </p>
        )}
        {invoice.statut === 'brouillon' && !edit && (
          <p className="mt-4 rounded-lg bg-navy-50 px-3 py-2 text-xs text-navy-500">
            Brouillon — modifiez les informations puis enregistrez pour la soumettre au circuit de validation.
          </p>
        )}
      </div>

      {showPdf && (
        <div className="card animate-fade-up overflow-hidden">
          <p className="border-b border-navy-100 bg-navy-50/60 px-4 py-2 text-xs text-navy-500">
            PDF généré par le serveur — {invoice.statut === 'emise' ? 'facture émise (simulation)' : 'filigrane BROUILLON tant que la facture n’est pas émise'}.
          </p>
          <iframe title={`PDF ${invoice.numero}`} src={pdfUrl} className="h-[80vh] w-full" />
        </div>
      )}
    </div>
  );
}
