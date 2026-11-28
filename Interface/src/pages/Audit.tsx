import { useMemo, useState } from 'react';
import { CheckCircle2, Download, History, Search, XCircle, AlertTriangle } from 'lucide-react';
import { EmptyState, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { formatDateTime } from '@/lib/format';
import type { AuditAction } from '@/types/models';

const ACTION_LABELS: Record<AuditAction, string> = {
  upload: 'Import',
  extraction: 'Extraction',
  correction: 'Correction',
  validation: 'Validation',
  rejet: 'Rejet',
  emission: 'Émission',
  creation: 'Création',
  modification: 'Modification',
  anomalie_resolue: 'Anomalie résolue',
  relance: 'Relance',
  paiement: 'Paiement',
  avoir: 'Avoir',
  connexion: 'Connexion / accès',
};

export default function Audit() {
  const entries = useSyncStore(() => api.listAudit());
  const [query, setQuery] = useState('');
  const [actionFiltre, setActionFiltre] = useState<'tous' | AuditAction>('tous');

  const actions = useMemo(
    () => Array.from(new Set(entries.map((e) => e.action))),
    [entries]
  );

  const filtrées = useMemo(() => {
    const q = query.toLowerCase();
    return entries.filter(
      (e) =>
        (actionFiltre === 'tous' || e.action === actionFiltre) &&
        (!q ||
          e.libelle.toLowerCase().includes(q) ||
          e.utilisateur.toLowerCase().includes(q) ||
          (e.documentNom ?? '').toLowerCase().includes(q) ||
          (e.entite ?? '').toLowerCase().includes(q))
    );
  }, [entries, query, actionFiltre]);

  const exporter = () => {
    const csv =
      'Utilisateur;Action;Libelle;Document;Entite;Statut;Date\n' +
      entries
        .map((e) => [e.utilisateur, ACTION_LABELS[e.action], e.libelle, e.documentNom ?? '', e.entite ?? '', e.statut, e.date].join(';'))
        .join('\n');
    const blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'nova-facture-journal-audit.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Historique et audit"
        description="Journal complet et infalsifiable des opérations : utilisateur, action, document concerné et résultat."
        actions={
          <button className="btn-outline" onClick={exporter}>
            <Download size={15} /> Exporter le journal
          </button>
        }
      />

      <div className="card">
        <div className="flex flex-wrap items-center gap-3 border-b border-navy-100 p-4">
          <div className="relative min-w-[220px] flex-1">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-navy-300" />
            <input className="input pl-9" placeholder="Rechercher un utilisateur, une action, un document…" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <select className="input w-auto" value={actionFiltre} onChange={(e) => setActionFiltre(e.target.value as AuditAction | 'tous')}>
            <option value="tous">Toutes les actions</option>
            {actions.map((a) => (
              <option key={a} value={a}>{ACTION_LABELS[a]}</option>
            ))}
          </select>
        </div>

        {filtrées.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={<History size={26} />} title="Aucune entrée" description="Aucune opération ne correspond à cette recherche." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="table-head">Utilisateur</th>
                  <th className="table-head">Action</th>
                  <th className="table-head">Détail</th>
                  <th className="table-head">Document</th>
                  <th className="table-head">Entité</th>
                  <th className="table-head">Résultat</th>
                  <th className="table-head">Date</th>
                </tr>
              </thead>
              <tbody>
                {filtrées.map((e) => (
                  <tr key={e.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/50">
                    <td className="px-4 py-3">
                      <span className="flex items-center gap-2">
                        <span className="grid h-7 w-7 flex-none place-items-center rounded-full bg-navy-100 text-[10px] font-bold text-navy-600">
                          {e.utilisateur.split(' ').map((m) => m[0]).slice(0, 2).join('')}
                        </span>
                        <span className="font-medium text-navy-800">{e.utilisateur}</span>
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="badge bg-navy-50 text-navy-600">{ACTION_LABELS[e.action]}</span>
                    </td>
                    <td className="max-w-[280px] px-4 py-3 text-navy-700">{e.libelle}</td>
                    <td className="max-w-[180px] truncate px-4 py-3 font-mono text-xs text-navy-500">{e.documentNom ?? '—'}</td>
                    <td className="px-4 py-3 text-navy-600">{e.entite ?? '—'}</td>
                    <td className="px-4 py-3">
                      {e.statut === 'succes' ? (
                        <span className="badge bg-success-50 text-success-700"><CheckCircle2 size={12} /> Succès</span>
                      ) : e.statut === 'echec' ? (
                        <span className="badge bg-danger-50 text-danger-600"><XCircle size={12} /> Échec</span>
                      ) : (
                        <span className="badge bg-warning-50 text-warning-700"><AlertTriangle size={12} /> Avertissement</span>
                      )}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-xs text-navy-500">{formatDateTime(e.date)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
