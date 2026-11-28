import { useCallback, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CloudUpload,
  FileText,
  Loader2,
  Receipt,
  ScanText,
  Search,
} from 'lucide-react';
import { EmptyState, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import type { DocumentInfo } from '@/types/models';

const TYPE_LABELS: Record<DocumentInfo['type'], string> = {
  facture_fournisseur: 'Facture fournisseur',
  facture_client: 'Facture client',
  devis: 'Devis',
  autre: 'Autre',
};
import { formatTaille, formatDate } from '@/lib/format';

const EXTRACTION_LABELS: Record<string, { label: string; style: string }> = {
  en_attente: { label: 'En attente', style: 'bg-navy-100 text-navy-700' },
  en_cours: { label: 'Extraction en cours', style: 'bg-teal-50 text-teal-700' },
  termine: { label: 'Extraction terminée', style: 'bg-success-50 text-success-700' },
  echec: { label: 'Échec', style: 'bg-danger-50 text-danger-600' },
};

export default function Documents() {
  const documents = useSyncStore(() => api.listDocuments());
  const [dragOver, setDragOver] = useState(false);
  const [query, setQuery] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  const importer = useCallback((files: FileList | null) => {
    if (!files) return;
    Array.from(files).forEach((file) => {
      void api.uploadDocument(file);
    });
  }, []);

  const filtrés = documents.filter(
    (d) =>
      d.nom.toLowerCase().includes(query.toLowerCase()) ||
      EXTRACTION_LABELS[d.statutExtraction].label.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Documents"
        description="Importez un devis ou une facture PDF. Le texte est lu sur le serveur par des règles ; si la mise en forme n'est pas reconnue, le modèle local complète ce qui manque (environ 30 s) et chaque valeur proposée reste à confirmer. Un même fichier importé deux fois ne crée pas de doublon."
      />

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          importer(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`card flex cursor-pointer flex-col items-center justify-center gap-3 border-2 border-dashed py-14 text-center transition-colors ${
          dragOver ? 'border-teal-400 bg-teal-50/50' : 'border-navy-200 hover:border-teal-300 hover:bg-teal-50/30'
        }`}
      >
        <span className={`grid h-16 w-16 place-items-center rounded-2xl transition-colors ${dragOver ? 'bg-teal-500 text-white' : 'bg-navy-50 text-teal-500'}`}>
          <CloudUpload size={30} strokeWidth={1.6} />
        </span>
        <div>
          <p className="font-display text-lg font-bold text-navy-900">Glissez-déposez vos factures PDF ici</p>
          <p className="mt-1 text-sm text-navy-500">
            ou <span className="font-semibold text-teal-600">parcourez vos fichiers</span> — PDF jusqu'à 10 Mo
          </p>
        </div>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf"
          multiple
          className="hidden"
          onChange={(e) => {
            importer(e.target.files);
            e.target.value = '';
          }}
        />
      </div>

      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-navy-100 p-4">
          <h2 className="font-display font-bold text-navy-900">
            Documents importés <span className="ml-1 text-sm font-medium text-navy-400">({documents.length})</span>
          </h2>
          <div className="relative">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-navy-300" />
            <input
              className="input w-64 pl-9"
              placeholder="Rechercher un document…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        </div>

        {filtrés.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={<FileText size={26} />}
              title="Aucun document"
              description="Importez votre premier fichier PDF pour lancer une extraction."
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-navy-100">
                  <th className="table-head">Document</th>
                  <th className="table-head">Type</th>
                  <th className="table-head">Taille</th>
                  <th className="table-head">Importé le</th>
                  <th className="table-head">Statut d'extraction</th>
                  <th className="table-head text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {filtrés.map((doc) => {
                  const st = EXTRACTION_LABELS[doc.statutExtraction];
                  return (
                    <tr key={doc.id} className="border-b border-navy-50 last:border-0 hover:bg-navy-50/50">
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-3">
                          <span className="grid h-9 w-9 flex-none place-items-center rounded-lg bg-navy-50 text-navy-500">
                            <FileText size={16} />
                          </span>
                          <div>
                            <p className="max-w-[280px] truncate font-medium text-navy-800">{doc.nom}</p>
                            <p className="text-xs text-navy-400">
                              {doc.pages > 0 ? `${doc.pages} page${doc.pages > 1 ? 's' : ''}` : '—'}
                              {doc.extraction?.extracteur && ` · ${doc.extraction.extracteur}`}
                            </p>
                            {doc.erreur && <p className="max-w-[280px] text-xs text-danger-600">{doc.erreur}</p>}
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-navy-600">{TYPE_LABELS[doc.type] ?? 'Autre'}</td>
                      <td className="px-4 py-3 text-navy-600">{formatTaille(doc.taille)}</td>
                      <td className="px-4 py-3 text-navy-600">{formatDate(doc.dateUpload)}</td>
                      <td className="px-4 py-3">
                        <span className={`badge ${st.style}`}>
                          {doc.statutExtraction === 'en_cours' && <Loader2 size={12} className="animate-spin" />}
                          {st.label}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {doc.invoiceId ? (
                          <Link to={`/factures/${doc.invoiceId}`} className="btn-outline px-3 py-1.5 text-xs">
                            <Receipt size={14} /> Voir la facture
                          </Link>
                        ) : doc.statutExtraction === 'termine' ? (
                          <Link to={`/extraction/${doc.id}`} className="btn-accent px-3 py-1.5 text-xs">
                            <ScanText size={14} /> Vérifier l'extraction
                          </Link>
                        ) : (
                          <span className="text-xs text-navy-300">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
