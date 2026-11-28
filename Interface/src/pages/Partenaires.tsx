import { useMemo, useState } from 'react';
import { Building2, Plus, Search, Store } from 'lucide-react';
import { EmptyState, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import type { Partner, PartnerType } from '@/types/models';

const champVide: Omit<Partner, 'id'> = {
  type: 'client',
  nom: '',
  nif: '',
  email: '',
  telephone: '',
  adresse: '',
  ville: '',
  categorie: '',
  actif: true,
};

export default function Partenaires() {
  const partners = useSyncStore(() => api.listPartners());
  const [query, setQuery] = useState('');
  const [typeFiltre, setTypeFiltre] = useState<'tous' | PartnerType>('tous');
  const [editing, setEditing] = useState<(Omit<Partner, 'id'> & { id?: string }) | null>(null);

  const filtrés = useMemo(() => {
    const q = query.toLowerCase();
    return partners.filter(
      (p) =>
        (typeFiltre === 'tous' || p.type === typeFiltre) &&
        (!q || p.nom.toLowerCase().includes(q) || p.nif.toLowerCase().includes(q) || p.ville.toLowerCase().includes(q))
    );
  }, [partners, query, typeFiltre]);

  const save = () => {
    if (!editing || !editing.nom.trim()) return;
    api.savePartner(editing);
    setEditing(null);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Clients et fournisseurs"
        description="Registre des tiers : identifiant fiscal unique (IFU), coordonnées et historique de facturation."
        actions={
          <button className="btn-primary" onClick={() => setEditing({ ...champVide })}>
            <Plus size={16} /> Nouveau tiers
          </button>
        }
      />

      <div className="card">
        <div className="flex flex-wrap items-center gap-3 border-b border-navy-100 p-4">
          <div className="relative min-w-[220px] flex-1">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-navy-300" />
            <input className="input pl-9" placeholder="Rechercher un nom, IFU, ville…" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
          <div className="flex gap-1.5">
            {(['tous', 'client', 'fournisseur'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTypeFiltre(t)}
                className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
                  typeFiltre === t ? 'bg-navy-800 text-white' : 'bg-navy-50 text-navy-600 hover:bg-navy-100'
                }`}
              >
                {t === 'tous' ? 'Tous' : t === 'client' ? 'Clients' : 'Fournisseurs'}
              </button>
            ))}
          </div>
        </div>

        {filtrés.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={<Building2 size={26} />} title="Aucun tiers trouvé" description="Ajustez la recherche ou créez un nouveau tiers." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="table-head">Nom</th>
                  <th className="table-head">Type</th>
                  <th className="table-head">IFU</th>
                  <th className="table-head">Ville</th>
                  <th className="table-head">Contact</th>
                  <th className="table-head">Statut</th>
                  <th className="table-head text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {filtrés.map((p) => (
                  <tr key={p.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/50">
                    <td className="px-4 py-3">
                      <p className="font-medium text-navy-800">{p.nom}</p>
                      <p className="text-xs text-navy-400">{p.categorie}</p>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`badge ${p.type === 'client' ? 'bg-teal-50 text-teal-700' : 'bg-navy-100 text-navy-700'}`}>
                        {p.type === 'client' ? <><Building2 size={12} /> Client</> : <><Store size={12} /> Fournisseur</>}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-navy-600">{p.nif}</td>
                    <td className="px-4 py-3 text-navy-600">{p.ville}</td>
                    <td className="px-4 py-3">
                      <p className="text-xs text-navy-700">{p.email}</p>
                      <p className="text-xs text-navy-400">{p.telephone}</p>
                    </td>
                    <td className="px-4 py-3">
                      <span className={`badge ${p.actif ? 'bg-success-50 text-success-700' : 'bg-navy-100 text-navy-500'}`}>
                        {p.actif ? 'Actif' : 'Inactif'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button className="text-xs font-semibold text-teal-600 hover:underline" onClick={() => setEditing({ ...p })}>
                        Modifier
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-navy-950/50" onClick={() => setEditing(null)} />
          <div className="card animate-fade-up relative max-h-[90vh] w-full max-w-lg overflow-y-auto p-6 shadow-modal">
            <h3 className="font-display text-lg font-bold text-navy-900">
              {editing.id ? 'Modifier le tiers' : 'Nouveau tiers'}
            </h3>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label">Type</label>
                <select className="input" value={editing.type} onChange={(e) => setEditing({ ...editing, type: e.target.value as PartnerType })}>
                  <option value="client">Client</option>
                  <option value="fournisseur">Fournisseur</option>
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="label">Nom / Raison sociale *</label>
                <input className="input" value={editing.nom} onChange={(e) => setEditing({ ...editing, nom: e.target.value })} />
              </div>
              <div>
                <label className="label">IFU</label>
                <input className="input" value={editing.nif} onChange={(e) => setEditing({ ...editing, nif: e.target.value })} placeholder="IFU 0000000000000" />
              </div>
              <div>
                <label className="label">Catégorie</label>
                <input className="input" value={editing.categorie} onChange={(e) => setEditing({ ...editing, categorie: e.target.value })} />
              </div>
              <div>
                <label className="label">Email</label>
                <input type="email" className="input" value={editing.email} onChange={(e) => setEditing({ ...editing, email: e.target.value })} />
              </div>
              <div>
                <label className="label">Téléphone</label>
                <input className="input" value={editing.telephone} onChange={(e) => setEditing({ ...editing, telephone: e.target.value })} />
              </div>
              <div>
                <label className="label">Adresse</label>
                <input className="input" value={editing.adresse} onChange={(e) => setEditing({ ...editing, adresse: e.target.value })} />
              </div>
              <div>
                <label className="label">Ville</label>
                <input className="input" value={editing.ville} onChange={(e) => setEditing({ ...editing, ville: e.target.value })} />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <button className="btn-ghost" onClick={() => setEditing(null)}>Annuler</button>
              <button className="btn-accent" onClick={save} disabled={!editing.nom.trim()}>Enregistrer</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
