import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  BadgeCheck,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  Lock,
  Plus,
  Trash2,
} from 'lucide-react';
import { ConfidenceBadge, Field, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api, compterIncoherences } from '@/services/api';
import { computeTotals, ligneHT } from '@/lib/calculations';
import { formatMontant, formatTaille } from '@/lib/format';
import type { ExtractedDocument, ExtractedField, ExtractedItem } from '@/types/models';

// ---------------------------------------------------------------------------
// Aperçu du document réel (servi par le backend) à côté des champs extraits.
// ---------------------------------------------------------------------------

function PdfPreview({ id, nom, taille, pages }: { id: string; nom: string; taille: number; pages: number }) {
  const url = api.documentFileUrl(id);
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 border-b border-navy-100 bg-navy-50/60 px-4 py-3">
        <span className="grid h-9 w-9 place-items-center rounded-lg bg-white text-navy-500 shadow-sm">
          <FileText size={16} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-navy-800">{nom}</p>
          <p className="text-xs text-navy-400">{formatTaille(taille)} — {pages} page{pages > 1 ? 's' : ''}</p>
        </div>
        <a href={url} target="_blank" rel="noreferrer" className="btn-ghost px-2 py-1 text-xs" title="Ouvrir dans un onglet">
          <ExternalLink size={14} />
        </a>
      </div>
      <iframe title={`Document ${nom}`} src={url} className="min-h-[70vh] w-full flex-1 bg-navy-100/50" />
    </div>
  );
}

/** Extrait du document dont la valeur a été lue : la preuve affichée à côté de chaque champ. */
function SourceLine({ field }: { field: ExtractedField<unknown> }) {
  if (!field.source) return null;
  return (
    <p className="mt-1 truncate text-[11px] text-navy-400" title={field.source}>
      Source{field.page ? ` p.${field.page}` : ''} : « {field.source} »
    </p>
  );
}

function EditableValue<T extends string | number>({
  field,
  onChange,
  type = 'text',
  disabled = false,
}: {
  field: ExtractedField<T>;
  onChange: (value: T) => void;
  type?: 'text' | 'number' | 'date';
  disabled?: boolean;
}) {
  const ring =
    field.confidence === 'valide'
      ? 'focus:ring-success-500/40 border-navy-200'
      : field.confidence === 'a_verifier'
        ? 'border-warning-500/50 focus:ring-warning-500/40'
        : 'border-danger-500/60 focus:ring-danger-500/40 bg-danger-50/30';
  return (
    <input
      type={type}
      disabled={disabled}
      className={`input text-sm font-medium disabled:cursor-not-allowed disabled:opacity-70 ${ring}`}
      value={field.value}
      onChange={(e) => onChange((type === 'number' ? (Number(e.target.value) || 0) : e.target.value) as T)}
    />
  );
}

export default function ExtractionReview() {
  const { documentId = '' } = useParams();
  const navigate = useNavigate();
  const doc = useSyncStore(() => api.getDocument(documentId));
  const [expanded, setExpanded] = useState(true);
  const [envoi, setEnvoi] = useState(false);

  const extraction = doc?.extraction;
  const totauxRecalcules = useMemo(() => {
    if (!extraction) return null;
    return computeTotals(
      extraction.items.map((it) => ({
        id: it.id,
        designation: it.designation.value,
        quantite: it.quantite.value,
        prixUnitaire: it.prixUnitaire.value,
        tva: it.tva.value,
        remise: it.remise?.value ?? 0,
      }))
    );
  }, [extraction]);

  if (!doc) {
    return (
      <div className="space-y-4">
        <Link to="/documents" className="btn-ghost"><ArrowLeft size={16} /> Retour aux documents</Link>
        <p className="text-sm text-navy-500">Document introuvable.</p>
      </div>
    );
  }

  if (!extraction) {
    return (
      <div className="space-y-4">
        <Link to="/documents" className="btn-ghost"><ArrowLeft size={16} /> Retour aux documents</Link>
        <div className="card p-10 text-center">
          <p className="font-display font-bold text-navy-900">Extraction non disponible</p>
          <p className="mt-1 text-sm text-navy-500">
            {doc.statutExtraction === 'en_cours'
              ? "L'extraction est en cours, revenez dans un instant."
              : doc.statutExtraction === 'echec'
                ? `Échec de l'extraction : ${doc.erreur ?? 'raison inconnue'}`
                : "Ce document n'a pas encore été extrait."}
          </p>
        </div>
      </div>
    );
  }

  // Une facture a déjà été créée depuis ce document : l'extraction devient une archive en lecture seule.
  const locked = Boolean(doc.invoiceId);

  const setField = <T extends string | number>(path: string, value: T) => {
    if (locked) return;
    const updated: ExtractedDocument = JSON.parse(JSON.stringify(extraction));
    const keys = path.split('.');
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    let target: any = updated;
    for (let i = 0; i < keys.length - 1; i++) target = target[keys[i]];
    target[keys[keys.length - 1]] = { ...target[keys[keys.length - 1]], value, confidence: 'valide', message: undefined };
    api.saveExtraction(updated); // le serveur journalise les champs réellement modifiés
  };

  const setItemField = <T extends string | number>(itemId: string, key: keyof ExtractedItem, value: T) => {
    if (locked) return;
    const updated: ExtractedDocument = JSON.parse(JSON.stringify(extraction));
    const item = updated.items.find((it) => it.id === itemId);
    if (!item) return;
    const target = (item[key] ?? { value: 0, confidence: 'valide' }) as ExtractedField<string | number>;
    item[key] = { ...target, value, confidence: 'valide', message: undefined } as never;
    api.saveExtraction(updated);
  };

  const removeItem = (itemId: string) => {
    if (locked) return;
    const updated: ExtractedDocument = JSON.parse(JSON.stringify(extraction));
    updated.items = updated.items.filter((it) => it.id !== itemId);
    api.saveExtraction(updated);
  };

  const addItem = () => {
    if (locked) return;
    const updated: ExtractedDocument = JSON.parse(JSON.stringify(extraction));
    updated.items.push({
      id: `ex-it-${Date.now()}`,
      designation: { value: '', confidence: 'a_verifier' },
      quantite: { value: 1, confidence: 'a_verifier' },
      prixUnitaire: { value: 0, confidence: 'a_verifier' },
      tva: { value: 18, confidence: 'a_verifier' },
      remise: { value: 0, confidence: 'valide' },
    });
    api.saveExtraction(updated);
  };

  const incoherences = compterIncoherences(extraction);

  const valider = async () => {
    setEnvoi(true);
    // L'extraction corrigée part avec la demande : le serveur l'enregistre, l'audite et crée la facture.
    const invoice = await api.createInvoiceFromExtraction(extraction);
    setEnvoi(false);
    if (invoice) navigate(`/factures/${invoice.id}`);
  };

  return (
    <div className="space-y-5">
      <PageHeader
        title="Extraction intelligente"
        description="Comparez le document original avec les informations extraites, corrigez si nécessaire, puis validez pour créer la facture."
        actions={
          <>
            <Link to="/documents" className="btn-outline"><ArrowLeft size={16} /> Documents</Link>
            {locked ? (
              <Link to={`/factures/${doc.invoiceId}`} className="btn-accent">
                <BadgeCheck size={16} /> Voir la facture créée
              </Link>
            ) : (
              <button className="btn-accent" onClick={valider} disabled={extraction.items.length === 0 || envoi}>
                <BadgeCheck size={16} /> {envoi ? 'Création…' : 'Valider et créer la facture'}
              </button>
            )}
          </>
        }
      />

      {locked && (
        <div className="flex items-center gap-2 rounded-xl border border-navy-100 bg-navy-50 px-4 py-3 text-xs text-navy-600">
          <Lock size={14} /> Une facture a été créée depuis ce document : l'extraction est archivée en lecture seule. Les corrections se font désormais sur la facture.
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-warning-100 bg-warning-50 px-4 py-3 text-xs text-warning-700">
        <strong className="font-semibold">Extraction automatique ({extraction.extracteur ?? 'règles'}) :</strong>
        chaque valeur indique l'extrait du document dont elle provient. Vérifiez les champs signalés avant de valider ; les totaux qui font foi sont recalculés par le serveur.
        <span className="ml-auto">
          <span className={`badge ${incoherences > 0 ? 'bg-warning-100 text-warning-700' : 'bg-success-50 text-success-700'}`}>
            {incoherences} champ{incoherences > 1 ? 's' : ''} à vérifier ou incohérent{incoherences > 1 ? 's' : ''}
          </span>
        </span>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {/* Colonne gauche : aperçu */}
        <div className="card animate-fade-up overflow-hidden lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)]">
          <PdfPreview id={doc.id} nom={doc.nom} taille={doc.taille} pages={doc.pages} />
        </div>

        {/* Colonne droite : champs extraits */}
        <div className="animate-fade-up space-y-4">
          <div className="card p-5">
            <h3 className="mb-4 font-display font-bold text-navy-900">Informations extraites</h3>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Field label={extraction.kind === 'devis' ? 'Numéro du devis' : 'Numéro de facture'} badge={<ConfidenceBadge level={extraction.numeroFacture.confidence} message={extraction.numeroFacture.message} />}>
                <EditableValue disabled={locked} field={extraction.numeroFacture} onChange={(v) => setField('numeroFacture', v)} />
                <SourceLine field={extraction.numeroFacture} />
              </Field>
              <Field label="Date du document" badge={<ConfidenceBadge level={extraction.dateFacture.confidence} message={extraction.dateFacture.message} />}>
                <EditableValue disabled={locked} type="date" field={extraction.dateFacture} onChange={(v) => setField('dateFacture', v)} />
                <SourceLine field={extraction.dateFacture} />
              </Field>
              <Field label="Date d'échéance" badge={<ConfidenceBadge level={extraction.dateEcheance.confidence} message={extraction.dateEcheance.message} />}>
                <EditableValue disabled={locked} type="date" field={extraction.dateEcheance} onChange={(v) => setField('dateEcheance', v)} />
                {extraction.dateEcheance.calculee ? (
                  <p className="mt-1 text-[11px] text-navy-400">Calculée par le code à partir des conditions de paiement (non lue).</p>
                ) : (
                  <SourceLine field={extraction.dateEcheance} />
                )}
              </Field>
              {extraction.conditionsPaiement && (
                <Field label="Conditions de paiement" badge={<ConfidenceBadge level={extraction.conditionsPaiement.confidence} message={extraction.conditionsPaiement.message} />}>
                  <EditableValue disabled={locked} field={extraction.conditionsPaiement} onChange={(v) => setField('conditionsPaiement', v)} />
                  <SourceLine field={extraction.conditionsPaiement} />
                </Field>
              )}
              <Field label="Client" badge={<ConfidenceBadge level={extraction.client.confidence} message={extraction.client.message} />}>
                <EditableValue disabled={locked} field={extraction.client} onChange={(v) => setField('client', v)} />
                <SourceLine field={extraction.client} />
              </Field>
              <Field label="Fournisseur" badge={<ConfidenceBadge level={extraction.fournisseur.confidence} message={extraction.fournisseur.message} />}>
                <EditableValue disabled={locked} field={extraction.fournisseur} onChange={(v) => setField('fournisseur', v)} />
                <SourceLine field={extraction.fournisseur} />
              </Field>
            </div>
            {[extraction.numeroFacture, extraction.dateFacture, extraction.dateEcheance, extraction.client, extraction.fournisseur,
              extraction.conditionsPaiement]
              .filter((f): f is ExtractedField<string> => Boolean(f?.message))
              .map((f, i) => (
                <p key={i} className={`mt-3 rounded-lg px-3 py-2 text-xs ${f.confidence === 'incoherent' ? 'bg-danger-50 text-danger-600' : 'bg-warning-50 text-warning-700'}`}>
                  {f.message}
                </p>
              ))}
          </div>

          <div className="card">
            <button
              className="flex w-full items-center justify-between px-5 py-4"
              onClick={() => setExpanded(!expanded)}
            >
              <h3 className="font-display font-bold text-navy-900">
                Articles et lignes <span className="ml-1 text-sm font-medium text-navy-400">({extraction.items.length})</span>
              </h3>
              {expanded ? <ChevronUp size={18} className="text-navy-400" /> : <ChevronDown size={18} className="text-navy-400" />}
            </button>
            {expanded && (
              <div className="space-y-4 border-t border-navy-100 p-5">
                {extraction.items.map((item) => (
                  <div key={item.id} className="rounded-xl border border-navy-100 p-4">
                    <div className="mb-3 flex items-center justify-between">
                      <span className="text-xs font-bold uppercase tracking-wider text-navy-400">
                        Ligne{item.reference ? ` · ${item.reference}` : ''}
                      </span>
                      {!locked && (
                        <button
                          className="rounded-lg p-1.5 text-navy-300 transition-colors hover:bg-danger-50 hover:text-danger-500"
                          onClick={() => removeItem(item.id)}
                          title="Supprimer la ligne"
                        >
                          <Trash2 size={15} />
                        </button>
                      )}
                    </div>
                    <div className="space-y-3">
                      <Field label="Désignation" badge={<ConfidenceBadge level={item.designation.confidence} message={item.designation.message} />}>
                        <EditableValue disabled={locked} field={item.designation} onChange={(v) => setItemField(item.id, 'designation', v)} />
                        <SourceLine field={item.designation} />
                      </Field>
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <Field label="Quantité" badge={<ConfidenceBadge level={item.quantite.confidence} message={item.quantite.message} />}>
                          <EditableValue disabled={locked} type="number" field={item.quantite} onChange={(v) => setItemField(item.id, 'quantite', v)} />
                        </Field>
                        <Field label="Prix unitaire" badge={<ConfidenceBadge level={item.prixUnitaire.confidence} message={item.prixUnitaire.message} />}>
                          <EditableValue disabled={locked} type="number" field={item.prixUnitaire} onChange={(v) => setItemField(item.id, 'prixUnitaire', v)} />
                        </Field>
                        <Field label="Remise (%)" badge={<ConfidenceBadge level={item.remise?.confidence ?? 'valide'} message={item.remise?.message} />}>
                          <EditableValue disabled={locked} type="number" field={item.remise ?? { value: 0, confidence: 'valide' }} onChange={(v) => setItemField(item.id, 'remise', v)} />
                        </Field>
                        <Field label="TVA (%)" badge={<ConfidenceBadge level={item.tva.confidence} message={item.tva.message} />}>
                          <EditableValue disabled={locked} type="number" field={item.tva} onChange={(v) => setItemField(item.id, 'tva', v)} />
                        </Field>
                      </div>
                      {([item.designation, item.quantite, item.prixUnitaire, item.remise, item.tva] as Array<ExtractedField<unknown> | undefined>)
                        .filter((f): f is ExtractedField<unknown> => Boolean(f?.message))
                        .map((f, i) => (
                          <p key={i} className={`rounded-lg px-3 py-2 text-xs ${f.confidence === 'incoherent' ? 'bg-danger-50 text-danger-600' : 'bg-warning-50 text-warning-700'}`}>
                            {f.message}
                          </p>
                        ))}
                      <p className="text-right text-xs text-navy-400">
                        Ligne HT{item.remise?.value ? ` (après remise de ${item.remise.value} %)` : ''} :{' '}
                        <span className="font-semibold text-navy-700">
                          {formatMontant(ligneHT({ quantite: item.quantite.value, prixUnitaire: item.prixUnitaire.value, remise: item.remise?.value ?? 0 }))}
                        </span>
                      </p>
                    </div>
                  </div>
                ))}
                {!locked && (
                  <button className="btn-outline w-full" onClick={addItem}>
                    <Plus size={15} /> Ajouter une ligne
                  </button>
                )}
              </div>
            )}
          </div>

          {totauxRecalcules && (
            <div className="card p-5">
              <h3 className="mb-4 font-display font-bold text-navy-900">Totaux</h3>
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-navy-600">Total HT</span>
                    <ConfidenceBadge level={extraction.totalHTOcr.confidence} message={extraction.totalHTOcr.message} />
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold tabular-nums text-navy-900">{formatMontant(totauxRecalcules.totalHT)}</p>
                    {extraction.totalHTOcr.confidence !== 'valide' && (
                      <p className="text-xs text-danger-500 line-through">{formatMontant(extraction.totalHTOcr.value)}</p>
                    )}
                  </div>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm text-navy-600">TVA</span>
                    <ConfidenceBadge level={extraction.totalTVAOcr.confidence} message={extraction.totalTVAOcr.message} />
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold tabular-nums text-navy-900">{formatMontant(totauxRecalcules.totalTVA)}</p>
                    {extraction.totalTVAOcr.confidence !== 'valide' && (
                      <p className="text-xs text-danger-500 line-through">{formatMontant(extraction.totalTVAOcr.value)}</p>
                    )}
                  </div>
                </div>
                <div className="flex items-center justify-between gap-3 border-t border-navy-100 pt-3">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-navy-800">Total TTC</span>
                    <ConfidenceBadge level={extraction.totalTTCOcr.confidence} message={extraction.totalTTCOcr.message} />
                  </div>
                  <p className="font-display text-lg font-bold tabular-nums text-navy-900">{formatMontant(totauxRecalcules.totalTTC)}</p>
                </div>
                <p className="rounded-lg bg-navy-50 px-3 py-2 text-[11px] text-navy-500">
                  Les totaux sont recalculés de manière déterministe à partir des lignes corrigées — indépendamment de la lecture du document.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
