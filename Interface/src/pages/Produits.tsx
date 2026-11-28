import { useMemo, useState } from 'react';
import { Package, Plus, Search } from 'lucide-react';
import { EmptyState, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { formatMontant, formatNombre } from '@/lib/format';
import type { Product } from '@/types/models';

const champVide: Omit<Product, 'id'> = {
  reference: '',
  designation: '',
  categorie: '',
  prixUnitaire: 0,
  tva: 18,
  unite: 'unité',
  actif: true,
};

export default function Produits() {
  const products = useSyncStore(() => api.listProducts());
  const [query, setQuery] = useState('');
  const [editing, setEditing] = useState<(Omit<Product, 'id'> & { id?: string }) | null>(null);

  const filtrés = useMemo(() => {
    const q = query.toLowerCase();
    return products.filter(
      (p) => !q || p.designation.toLowerCase().includes(q) || p.reference.toLowerCase().includes(q) || p.categorie.toLowerCase().includes(q)
    );
  }, [products, query]);

  const save = () => {
    if (!editing || !editing.designation.trim()) return;
    api.saveProduct(editing);
    setEditing(null);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Produits et services"
        description="Catalogue utilisé pour vérifier les prix et taux de TVA extraits des documents."
        actions={
          <button className="btn-primary" onClick={() => setEditing({ ...champVide })}>
            <Plus size={16} /> Nouvel article
          </button>
        }
      />

      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-navy-100 p-4">
          <h2 className="font-display font-bold text-navy-900">
            Catalogue <span className="ml-1 text-sm font-medium text-navy-400">({products.length} articles)</span>
          </h2>
          <div className="relative">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-navy-300" />
            <input className="input w-64 pl-9" placeholder="Rechercher un article…" value={query} onChange={(e) => setQuery(e.target.value)} />
          </div>
        </div>

        {filtrés.length === 0 ? (
          <div className="p-6">
            <EmptyState icon={<Package size={26} />} title="Aucun article" description="Créez votre premier produit ou service." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="table-head">Référence</th>
                  <th className="table-head">Désignation</th>
                  <th className="table-head">Catégorie</th>
                  <th className="table-head text-right">Prix unitaire</th>
                  <th className="table-head text-right">TVA</th>
                  <th className="table-head">Statut</th>
                  <th className="table-head text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {filtrés.map((p) => (
                  <tr key={p.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/50">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-navy-700">{p.reference}</td>
                    <td className="max-w-[260px] truncate px-4 py-3 font-medium text-navy-800">{p.designation}</td>
                    <td className="px-4 py-3 text-navy-600">{p.categorie}</td>
                    <td className="px-4 py-3 text-right tabular-nums text-navy-800">
                      {formatMontant(p.prixUnitaire)}
                      <span className="ml-1 text-xs text-navy-400">/ {p.unite}</span>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-navy-600">{formatNombre(p.tva, 0)} %</td>
                    <td className="px-4 py-3">
                      <span className={`badge ${p.actif ? 'bg-success-50 text-success-700' : 'bg-navy-100 text-navy-500'}`}>
                        {p.actif ? 'Actif' : 'Archivé'}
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
          <div className="card animate-fade-up relative w-full max-w-lg p-6 shadow-modal">
            <h3 className="font-display text-lg font-bold text-navy-900">
              {editing.id ? 'Modifier l\u2019article' : 'Nouvel article'}
            </h3>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="label">Référence</label>
                <input className="input" value={editing.reference} onChange={(e) => setEditing({ ...editing, reference: e.target.value.toUpperCase() })} />
              </div>
              <div>
                <label className="label">Catégorie</label>
                <input className="input" value={editing.categorie} onChange={(e) => setEditing({ ...editing, categorie: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="label">Désignation *</label>
                <input className="input" value={editing.designation} onChange={(e) => setEditing({ ...editing, designation: e.target.value })} />
              </div>
              <div>
                <label className="label">Prix unitaire (FCFA)</label>
                <input type="number" className="input" value={editing.prixUnitaire} onChange={(e) => setEditing({ ...editing, prixUnitaire: Number(e.target.value) || 0 })} />
              </div>
              <div>
                <label className="label">TVA (%)</label>
                <select className="input" value={editing.tva} onChange={(e) => setEditing({ ...editing, tva: Number(e.target.value) })}>
                  <option value={0}>0 %</option>
                  <option value={9}>9 % (réduit)</option>
                  <option value={18}>18 % (normal)</option>
                </select>
              </div>
              <div>
                <label className="label">Unité</label>
                <input className="input" value={editing.unite} onChange={(e) => setEditing({ ...editing, unite: e.target.value })} />
              </div>
            </div>
            <div className="mt-6 flex justify-end gap-2">
              <button className="btn-ghost" onClick={() => setEditing(null)}>Annuler</button>
              <button className="btn-accent" onClick={save} disabled={!editing.designation.trim()}>Enregistrer</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
