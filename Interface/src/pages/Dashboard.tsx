import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BadgeCheck,
  BellRing,
  CircleDollarSign,
  FileCheck2,
  FileWarning,
  KeyRound,
  ScanText,
  Send,
  Undo2,
  Upload,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { formatMontant, formatMontantCompact, formatDateTime } from '@/lib/format';
import { STATUT_LABELS, STATUT_STYLES } from '@/lib/labels';
import type { InvoiceStatus } from '@/types/models';

const ACTION_ICONS = {
  upload: Upload,
  extraction: ScanText,
  correction: FileCheck2,
  validation: BadgeCheck,
  rejet: FileWarning,
  emission: Send,
  creation: FileCheck2,
  modification: FileCheck2,
  anomalie_resolue: FileWarning,
  relance: BellRing,
  paiement: CircleDollarSign,
  avoir: Undo2,
  connexion: KeyRound,
} as const;

function KpiCard({
  icon,
  label,
  value,
  sub,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub?: string;
  tone: string;
}) {
  return (
    <div className="card animate-fade-up p-5 transition-shadow hover:shadow-raised">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wider text-navy-500">{label}</span>
        <span className={`grid h-9 w-9 place-items-center rounded-lg ${tone}`}>{icon}</span>
      </div>
      <p className="mt-3 font-display text-3xl font-bold tracking-tight text-navy-900">{value}</p>
      {sub && <p className="mt-1 text-xs text-navy-400">{sub}</p>}
    </div>
  );
}

export default function Dashboard() {
  const stats = useSyncStore(() => api.dashboardStats());
  const activiteMensuelle = useSyncStore(() => api.monthlyActivity());
  const documentsRecents = useSyncStore(() => api.listDocuments().slice(0, 4));
  const activiteRecente = useSyncStore(() => api.listAudit().slice(0, 6));
  const facturesRecentes = useSyncStore(() => api.listInvoices().slice(0, 5));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Tableau de bord"
        description="Vue d'ensemble calculée à partir des factures enregistrées sur le serveur (jeu de démonstration fictif)."
        actions={
          <Link to="/documents" className="btn-primary">
            <Upload size={16} /> Importer un document
          </Link>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <KpiCard
          icon={<FileCheck2 size={18} className="text-navy-600" />}
          label="Factures traitées"
          value={String(stats.facturesTraitees)}
          sub="Hors brouillons et rejets"
          tone="bg-navy-100"
        />
        <KpiCard
          icon={<BadgeCheck size={18} className="text-warning-500" />}
          label="En attente de validation"
          value={String(stats.enAttenteValidation)}
          sub="Approbation humaine requise"
          tone="bg-warning-50"
        />
        <KpiCard
          icon={<Send size={18} className="text-teal-500" />}
          label="Factures émises"
          value={String(stats.facturesEmises)}
          sub="Après validation"
          tone="bg-teal-50"
        />
        <KpiCard
          icon={<FileWarning size={18} className="text-danger-500" />}
          label="Anomalies détectées"
          value={String(stats.anomaliesDetectees)}
          sub="À examiner"
          tone="bg-danger-50"
        />
        <KpiCard
          icon={<CircleDollarSign size={18} className="text-success-500" />}
          label="Montant total"
          value={formatMontantCompact(stats.montantTotal)}
          sub="Toutes factures actives"
          tone="bg-success-50"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <div className="card animate-fade-up p-5 xl:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="font-display font-bold text-navy-900">Activité mensuelle</h2>
              <p className="text-xs text-navy-400">Factures par mois de facturation et montants TTC (hors brouillons)</p>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={activiteMensuelle} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="gFactures" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#2b8f93" stopOpacity={0.35} />
                    <stop offset="100%" stopColor="#2b8f93" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e6ecf6" vertical={false} />
                <XAxis dataKey="mois" tick={{ fontSize: 12, fill: '#6d8cba' }} axisLine={false} tickLine={false} />
                <YAxis yAxisId="left" allowDecimals={false} tick={{ fontSize: 12, fill: '#6d8cba' }} axisLine={false} tickLine={false} />
                <YAxis yAxisId="right" orientation="right" tickFormatter={(v: number) => `${Math.round(v / 1_000_000)}M`} tick={{ fontSize: 12, fill: '#6d8cba' }} axisLine={false} tickLine={false} />
                <Tooltip
                  formatter={(value, name) =>
                    name === 'montantTotal' ? [formatMontant(Number(value)), 'Montant total'] : [String(value), 'Factures traitées']
                  }
                  contentStyle={{ borderRadius: 10, border: '1px solid #e6ecf6', fontSize: 12 }}
                />
                <Area yAxisId="left" type="monotone" dataKey="facturesTraitees" stroke="#2b8f93" strokeWidth={2} fill="url(#gFactures)" />
                <Area yAxisId="right" type="monotone" dataKey="montantTotal" stroke="#4a6ba3" strokeWidth={2} strokeDasharray="4 4" fill="transparent" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card animate-fade-up p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display font-bold text-navy-900">Documents récents</h2>
            <Link to="/documents" className="flex items-center gap-1 text-xs font-semibold text-teal-600 hover:text-teal-700">
              Tout voir <ArrowRight size={12} />
            </Link>
          </div>
          <ul className="space-y-3">
            {documentsRecents.length === 0 && (
              <li className="rounded-lg border border-dashed border-navy-200 p-4 text-center text-xs text-navy-400">
                Aucun document importé. Les PDF de démonstration sont dans <code>data/demo_pdfs/</code>.
              </li>
            )}
            {documentsRecents.map((doc) => (
              <li key={doc.id}>
                <Link
                  to={`/extraction/${doc.id}`}
                  className="flex items-center gap-3 rounded-lg border border-navy-100 p-3 transition-colors hover:border-teal-300 hover:bg-teal-50/40"
                >
                  <span className="grid h-9 w-9 flex-none place-items-center rounded-lg bg-navy-50 text-navy-500">
                    <FileCheck2 size={16} />
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-navy-800">{doc.nom}</span>
                    <span className="text-xs text-navy-400">
                      {new Date(doc.dateUpload).toLocaleDateString('fr-FR')} — {doc.pages} page{doc.pages > 1 ? 's' : ''}
                    </span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <div className="card animate-fade-up p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display font-bold text-navy-900">Dernières factures</h2>
            <Link to="/factures" className="flex items-center gap-1 text-xs font-semibold text-teal-600 hover:text-teal-700">
              Tout voir <ArrowRight size={12} />
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="table-head">Numéro</th>
                  <th className="table-head">Client</th>
                  <th className="table-head text-right">Total TTC</th>
                  <th className="table-head">Statut</th>
                </tr>
              </thead>
              <tbody>
                {facturesRecentes.map((inv) => (
                  <tr key={inv.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/50">
                    <td className="px-4 py-3">
                      <Link to={`/factures/${inv.id}`} className="font-semibold text-navy-800 hover:text-teal-600">
                        {inv.numero}
                      </Link>
                    </td>
                    <td className="max-w-[160px] truncate px-4 py-3 text-navy-600">{inv.clientNom}</td>
                    <td className="px-4 py-3 text-right font-medium tabular-nums text-navy-800">{formatMontant(inv.totals.totalTTC)}</td>
                    <td className="px-4 py-3">
                      <span className={`badge ${STATUT_STYLES[inv.statut as InvoiceStatus]}`}>{STATUT_LABELS[inv.statut]}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card animate-fade-up p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-display font-bold text-navy-900">Activité récente</h2>
            <Link to="/audit" className="flex items-center gap-1 text-xs font-semibold text-teal-600 hover:text-teal-700">
              Historique complet <ArrowRight size={12} />
            </Link>
          </div>
          <ul className="space-y-1">
            {activiteRecente.map((entry) => {
              const Icon = ACTION_ICONS[entry.action] ?? FileCheck2;
              return (
                <li key={entry.id} className="flex items-start gap-3 rounded-lg px-2 py-2 hover:bg-navy-50/60">
                  <span className="mt-0.5 grid h-8 w-8 flex-none place-items-center rounded-lg bg-navy-50 text-navy-500">
                    <Icon size={14} />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm text-navy-800">{entry.libelle}</p>
                    <p className="text-xs text-navy-400">
                      {entry.utilisateur} — {formatDateTime(entry.date)}
                    </p>
                  </div>
                  <span
                    className={`mt-1 h-2 w-2 flex-none rounded-full ${
                      entry.statut === 'succes' ? 'bg-success-500' : entry.statut === 'echec' ? 'bg-danger-500' : 'bg-warning-500'
                    }`}
                  />
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </div>
  );
}
