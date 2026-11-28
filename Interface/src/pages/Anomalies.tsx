import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  CalendarX2,
  Calculator,
  CheckCheck,
  CopyX,
  FileQuestion,
  HelpCircle,
  PackageX,
  Stamp,
  Store,
  TrendingUp,
  Truck,
  UserX,
  XCircle,
} from 'lucide-react';
import { EmptyState, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { formatDateTime } from '@/lib/format';
import { SEVERITE_STYLES, TYPE_ANOMALIE_LABELS } from '@/lib/labels';
import type { Anomalie, AnomalieSeverite, AnomalieStatut, AnomalieType } from '@/types/models';

const TYPE_ICONS: Record<AnomalieType, React.ElementType> = {
  doublon: CopyX,
  calcul: Calculator,
  information_manquante: FileQuestion,
  date_invalide: CalendarX2,
  montant_inhabituel: TrendingUp,
  produit_inconnu: PackageX,
  fournisseur_inconnu: Store,
  client_inconnu: UserX,
  livraison: Truck,
};

const STATUT_FILTRES: Array<{ key: 'toutes' | AnomalieStatut; label: string }> = [
  { key: 'toutes', label: 'Toutes' },
  { key: 'nouvelle', label: 'À examiner' },
  { key: 'corrigee', label: 'Corrigées' },
  { key: 'acceptee', label: 'Acceptées' },
  { key: 'rejetee', label: 'Rejetées' },
];

const SEVERITE_LABELS: Record<AnomalieSeverite, string> = {
  critique: 'Critique',
  majeure: 'Majeure',
  mineure: 'Mineure',
};

export default function Anomalies() {
  const anomalies = useSyncStore(() => api.listAnomalies());
  const invoices = useSyncStore(() => api.listInvoices());
  const [filtre, setFiltre] = useState<'toutes' | AnomalieStatut>('nouvelle');

  // « À examiner » = anomalies nouvelles des factures encore ouvertes (celles des factures émises ou
  // rejetées sont conservées pour l'historique, visibles dans « Toutes »).
  const ouverte = (a: Anomalie) => !api.isClosedInvoice(a.invoiceId);
  const filtrées = useMemo(
    () => anomalies.filter((a) => filtre === 'toutes' || (a.statut === filtre && (filtre !== 'nouvelle' || ouverte(a)))),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [anomalies, invoices, filtre]
  );

  const compteurs = {
    nouvelles: anomalies.filter((a) => a.statut === 'nouvelle' && ouverte(a)).length,
    critiques: anomalies.filter((a) => a.statut === 'nouvelle' && ouverte(a) && a.severite === 'critique').length,
  };

  const regles = [
    { icon: CopyX, label: 'Doublons (même fichier, ou même n° source chez le même fournisseur)' },
    { icon: Calculator, label: 'Total imprimé vs recalcul HT / TVA / TTC ; TVA vs catalogue' },
    { icon: FileQuestion, label: 'Client, date, quantité, prix ou lignes manquants' },
    { icon: CalendarX2, label: 'Échéance absente ou antérieure à la facture' },
    { icon: TrendingUp, label: 'Prix hors tolérance du catalogue (± 10 %)' },
    { icon: PackageX, label: 'Produits absents du catalogue' },
    { icon: Store, label: 'Clients et fournisseurs inconnus du référentiel' },
    { icon: Stamp, label: 'Code MECeF/DGI absent (exigence à confirmer)' },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Anomalies"
        description="Contrôles déterministes exécutés par le serveur à chaque création, modification, approbation et émission. Une anomalie critique ne disparaît que si la donnée est corrigée ; une anomalie majeure bloque l'approbation tant qu'un humain ne l'a pas examinée."
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <h2 className="font-display font-bold text-navy-900">Contrôles actifs</h2>
          <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            {regles.map(({ icon: Icon, label }) => (
              <div key={label} className="flex items-center gap-3 rounded-lg bg-navy-50/60 px-3 py-2.5">
                <Icon size={16} className="flex-none text-teal-600" />
                <span className="text-sm text-navy-700">{label}</span>
                <CheckCheck size={14} className="ml-auto flex-none text-success-500" />
              </div>
            ))}
          </div>
        </div>
        <div className="card flex flex-col justify-center gap-4 p-5">
          <div className="flex items-center gap-4">
            <span className="grid h-12 w-12 place-items-center rounded-xl bg-warning-50 text-warning-500">
              <AlertCircle size={22} />
            </span>
            <div>
              <p className="font-display text-2xl font-bold text-navy-900">{compteurs.nouvelles}</p>
              <p className="text-xs text-navy-500">anomalie(s) à examiner</p>
            </div>
          </div>
          <div className="flex items-center gap-4">
            <span className="grid h-12 w-12 place-items-center rounded-xl bg-danger-50 text-danger-500">
              <XCircle size={22} />
            </span>
            <div>
              <p className="font-display text-2xl font-bold text-navy-900">{compteurs.critiques}</p>
              <p className="text-xs text-navy-500">de sévérité critique</p>
            </div>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {STATUT_FILTRES.map((f) => (
          <button
            key={f.key}
            onClick={() => setFiltre(f.key)}
            className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
              filtre === f.key ? 'bg-navy-800 text-white' : 'bg-navy-50 text-navy-600 hover:bg-navy-100'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {filtrées.length === 0 ? (
        <EmptyState
          icon={<CheckCheck size={26} />}
          title="Aucune anomalie dans cette vue"
          description="Tous les contrôles sont au vert pour les documents en cours."
        />
      ) : (
        <div className="space-y-3">
          {filtrées.map((a: Anomalie) => {
            const Icon = TYPE_ICONS[a.type] ?? HelpCircle;
            const invoice = a.invoiceId ? invoices.find((i) => i.id === a.invoiceId) : undefined;
            const iconColor =
              a.severite === 'critique' ? 'text-danger-500 bg-danger-50'
              : a.severite === 'majeure' ? 'text-warning-500 bg-warning-50'
              : 'text-navy-500 bg-navy-100';
            return (
              <div key={a.id} className="card animate-fade-up p-5">
                <div className="flex flex-wrap items-start gap-4">
                  <span className={`grid h-10 w-10 flex-none place-items-center rounded-xl ${iconColor}`}>
                    <Icon size={18} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="font-display font-bold text-navy-900">{a.titre}</h3>
                      <span className={`badge ${SEVERITE_STYLES[a.severite]}`}>{SEVERITE_LABELS[a.severite]}</span>
                      <span className="badge bg-navy-100 text-navy-600">{TYPE_ANOMALIE_LABELS[a.type]}</span>
                      {a.statut !== 'nouvelle' && (
                        <span className="badge bg-success-50 text-success-700">
                          {{ corrigee: 'Corrigée', acceptee: 'Acceptée', rejetee: 'Rejetée', nouvelle: '' }[a.statut]}
                        </span>
                      )}
                    </div>
                    <p className="mt-1.5 text-sm text-navy-600">{a.description}</p>
                    <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-navy-400">
                      <span>Détecté le {formatDateTime(a.dateDetection)}</span>
                      {invoice && (
                        <span>
                          Facture :{' '}
                          <Link to={`/factures/${invoice.id}`} className="font-semibold text-teal-600 hover:underline">
                            {invoice.numero}
                          </Link>
                        </span>
                      )}
                      {a.champ && <span>Champ : <code className="rounded bg-navy-50 px-1">{a.champ}</code></span>}
                      {a.valeurDetectee && <span>Détecté : <b className="text-danger-500">{a.valeurDetectee}</b></span>}
                      {a.valeurAttendue && <span>Attendu : <b className="text-success-600">{a.valeurAttendue}</b></span>}
                    </div>
                  </div>
                  {a.statut === 'nouvelle' && !ouverte(a) && (
                    <span className="badge bg-navy-50 text-navy-500">
                      Facture {invoice?.statut === 'rejetee' ? 'rejetée' : 'close'} — conservée pour l'historique
                    </span>
                  )}
                  {a.statut === 'nouvelle' && ouverte(a) && api.can('saisie') && (
                    <div className="flex flex-wrap gap-2">
                      {a.severite !== 'critique' && !api.can('approbation') && (
                        <span className="badge bg-navy-50 text-navy-500" title="Accepter ou rejeter une anomalie lève un blocage">
                          Décision réservée au rôle approbation
                        </span>
                      )}
                      {a.severite !== 'critique' && api.can('approbation') && (
                        <button
                          className="btn-accent px-3 py-1.5 text-xs"
                          title="L'écart est justifié : il ne bloque plus l'approbation (décision journalisée)"
                          onClick={() => api.setAnomalieStatut(a.id, 'acceptee')}
                        >
                          <CheckCheck size={14} /> Accepter
                        </button>
                      )}
                      <button
                        className="btn-outline px-3 py-1.5 text-xs"
                        title="Le serveur vérifie que l'anomalie n'est plus détectée"
                        onClick={() => api.setAnomalieStatut(a.id, 'corrigee')}
                      >
                        Corrigée
                      </button>
                      {a.severite !== 'critique' && api.can('approbation') && (
                        <button
                          className="btn-danger px-3 py-1.5 text-xs"
                          title="Fausse alerte (décision journalisée)"
                          onClick={() => api.setAnomalieStatut(a.id, 'rejetee')}
                        >
                          <XCircle size={14} /> Rejeter
                        </button>
                      )}
                      {a.severite === 'critique' && invoice && (
                        <Link to={`/factures/${invoice.id}`} className="btn-primary px-3 py-1.5 text-xs">
                          Corriger la facture
                        </Link>
                      )}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
