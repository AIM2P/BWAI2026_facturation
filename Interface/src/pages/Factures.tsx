import { useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Download, Eye, Plus, Search, ShoppingCart } from 'lucide-react';
import { EmptyState, PageHeader, StatutBadge } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { formatMontant, formatDate } from '@/lib/format';
import { STATUT_LABELS, STATUT_STYLES } from '@/lib/labels';
import type { InvoiceStatus } from '@/types/models';

const statuts: InvoiceStatus[] = [
  'brouillon',
  'en_traitement',
  'en_attente_validation',
  'approuvee',
  'emise',
  'rejetee',
];

export default function Factures() {
  const navigate = useNavigate();
  const factures = useSyncStore(() => api.listInvoices());
  const [query, setQuery] = useState('');
  const [statutFiltre, setStatutFiltre] = useState<'tous' | InvoiceStatus>('tous');

  const filtrées = useMemo(() => {
    const q = query.toLowerCase();
    return factures.filter((inv) => {
      const matchStatut = statutFiltre === 'tous' || inv.statut === statutFiltre;
      const matchQuery =
        !q ||
        inv.numero.toLowerCase().includes(q) ||
        inv.clientNom.toLowerCase().includes(q) ||
        inv.fournisseurNom.toLowerCase().includes(q) ||
        inv.objet.toLowerCase().includes(q);
      return matchStatut && matchQuery;
    });
  }, [factures, query, statutFiltre]);

  const creerBrouillon = async () => {
    // Le serveur attribue un numéro provisoire ; le numéro définitif n'existe qu'à l'émission.
    const saved = await api.createInvoice({ objet: 'Nouvelle facture', dateFacture: new Date().toISOString().slice(0, 10) });
    if (saved) navigate(`/factures/${saved.id}`);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Factures"
        description="Recherchez, filtrez et gérez le cycle de vie complet de vos factures. Aucune facture n'est émise sans approbation humaine."
        actions={
          <button className="btn-primary" onClick={creerBrouillon}>
            <Plus size={16} /> Nouvelle facture
          </button>
        }
      />

      <div className="card">
        <div className="flex flex-wrap items-center gap-3 border-b border-navy-100 p-4">
          <div className="relative min-w-[220px] flex-1">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-navy-300" />
            <input
              className="input pl-9"
              placeholder="Rechercher par numéro, client, fournisseur, objet…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="flex flex-wrap gap-1.5">
            <button
              onClick={() => setStatutFiltre('tous')}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
                statutFiltre === 'tous' ? 'bg-navy-800 text-white' : 'bg-navy-50 text-navy-600 hover:bg-navy-100'
              }`}
            >
              Toutes ({factures.length})
            </button>
            {statuts.map((s) => {
              const count = factures.filter((i) => i.statut === s).length;
              if (count === 0) return null;
              return (
                <button
                  key={s}
                  onClick={() => setStatutFiltre(s)}
                  className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
                    statutFiltre === s ? 'bg-navy-800 text-white' : 'bg-navy-50 text-navy-600 hover:bg-navy-100'
                  }`}
                >
                  {STATUT_LABELS[s]} ({count})
                </button>
              );
            })}
          </div>
        </div>

        {filtrées.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<ShoppingCart size={26} />}
              title="Aucune facture trouvée"
              description="Ajustez votre recherche ou vos filtres, ou créez une nouvelle facture."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="table-head">Numéro</th>
                  <th className="table-head">Objet</th>
                  <th className="table-head">Client</th>
                  <th className="table-head">Fournisseur</th>
                  <th className="table-head">Échéance</th>
                  <th className="table-head text-right">Total TTC</th>
                  <th className="table-head">Statut</th>
                  <th className="table-head text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtrées.map((inv) => (
                  <tr key={inv.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/50">
                    <td className="px-4 py-3">
                      <Link to={`/factures/${inv.id}`} className="font-semibold text-navy-800 hover:text-teal-600">
                        {inv.numero}
                      </Link>
                      {inv.typeDocument === 'avoir' && (
                        <span className="ml-2 rounded-full bg-teal-50 px-1.5 py-0.5 text-[10px] font-bold text-teal-700" title={`Avoir sur ${inv.avoirDeNumero}`}>
                          Avoir
                        </span>
                      )}
                      {(inv.avoirs?.length ?? 0) > 0 && (
                        <span className="ml-2 rounded-full bg-navy-100 px-1.5 py-0.5 text-[10px] font-bold text-navy-600" title="Avoir(s) émis sur cette facture">
                          {inv.resteDu === 0 ? 'Soldée par avoir' : 'Avoir partiel'}
                        </span>
                      )}
                      {inv.anomalieCount > 0 && (
                        <span className="ml-2 rounded-full bg-danger-50 px-1.5 py-0.5 text-[10px] font-bold text-danger-600" title="Anomalies à examiner">
                          {inv.anomalieCount}
                        </span>
                      )}
                    </td>
                    <td className="max-w-[200px] truncate px-4 py-3 text-navy-600">{inv.objet}</td>
                    <td className="max-w-[160px] truncate px-4 py-3 text-navy-600">{inv.clientNom || '—'}</td>
                    <td className="max-w-[160px] truncate px-4 py-3 text-navy-600">{inv.fournisseurNom || '—'}</td>
                    <td className="px-4 py-3 text-navy-600">{formatDate(inv.dateEcheance)}</td>
                    <td className={`px-4 py-3 text-right font-medium tabular-nums ${inv.totals.totalTTC < 0 ? 'text-teal-700' : 'text-navy-800'}`}>
                      {formatMontant(inv.totals.totalTTC)}
                    </td>
                    <td className="px-4 py-3">
                      <StatutBadge statut={inv.statut} label={STATUT_LABELS[inv.statut]} style={STATUT_STYLES[inv.statut]} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/factures/${inv.id}`}
                        className="inline-flex items-center gap-1 rounded-lg px-2 py-1.5 text-xs font-semibold text-teal-600 hover:bg-teal-50"
                      >
                        <Eye size={14} /> Détails
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="flex items-center justify-between border-t border-navy-100 px-4 py-3 text-xs text-navy-400">
          <span>{filtrées.length} facture{filtrées.length > 1 ? 's' : ''} affichée{filtrées.length > 1 ? 's' : ''}</span>
          <span className="flex items-center gap-1"><Download size={12} /> Export PDF/CSV disponible dans la fiche détaillée</span>
        </div>
      </div>
    </div>
  );
}
