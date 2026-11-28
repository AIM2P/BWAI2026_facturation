import { Building2, Cpu, Database, Info, ScanText, Server, ShieldCheck, User } from 'lucide-react';
import { PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';

const PERMISSIONS: Record<string, string> = {
  lecture: 'Consultation des factures, pièces et du journal (aucune modification)',
  saisie: 'Import, correction, saisie des factures, bons de livraison, paiements',
  approbation: 'Saisie + approbation, rejet, émission, avoirs, rectificatives, relances, référentiels',
};

export default function Parametres() {
  const health = useSyncStore(() => api.health);
  const status = useSyncStore(() => api.status);
  const user = useSyncStore(() => api.user);
  return (
    <div className="space-y-6">
      <PageHeader
        title="Paramètres"
        description="Configuration de la plateforme et de l'organisation (démonstration)."
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="card p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-navy-50 text-navy-600"><Building2 size={18} /></span>
            <h2 className="font-display font-bold text-navy-900">Organisation</h2>
          </div>
          <div className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between border-b border-navy-50 pb-2"><span className="text-navy-500">Nom</span><span className="font-medium text-navy-800">Direction Générale — Démonstration</span></div>
            <div className="flex justify-between border-b border-navy-50 pb-2"><span className="text-navy-500">IFU</span><span className="font-mono text-xs text-navy-700">IFU 3200000000000 (fictif)</span></div>
            <div className="flex justify-between border-b border-navy-50 pb-2"><span className="text-navy-500">Devise</span><span className="font-medium text-navy-800">FCFA (XOF)</span></div>
            <div className="flex justify-between"><span className="text-navy-500">Langue</span><span className="font-medium text-navy-800">Français</span></div>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-navy-50 text-navy-600"><User size={18} /></span>
            <h2 className="font-display font-bold text-navy-900">Utilisateur connecté</h2>
          </div>
          <div className="mt-4 space-y-3 text-sm">
            <div className="flex justify-between border-b border-navy-50 pb-2"><span className="text-navy-500">Nom</span><span className="font-medium text-navy-800">{user?.nom}</span></div>
            <div className="flex justify-between border-b border-navy-50 pb-2"><span className="text-navy-500">Rôle</span><span className="font-medium text-navy-800">{user?.roleLibelle}</span></div>
            <div className="flex justify-between gap-4"><span className="text-navy-500">Permissions</span><span className="text-right font-medium text-navy-800">{user ? PERMISSIONS[user.role] : ''}</span></div>
            <div className="flex justify-between gap-4 border-t border-navy-50 pt-2">
              <span className="text-navy-500">Contrôle des quatre yeux</span>
              <span className="text-right font-medium text-navy-800">
                {health?.quatreYeux ? 'Actif : l’approbateur doit être différent de la personne qui a saisi' : 'Inactif (option NOVA_QUATRE_YEUX=1)'}
              </span>
            </div>
          </div>
        </div>

        <div className="card p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-teal-50 text-teal-600"><ShieldCheck size={18} /></span>
            <h2 className="font-display font-bold text-navy-900">Règles de validation</h2>
          </div>
          <ul className="mt-4 space-y-2 text-sm text-navy-700">
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Toute facture doit être approuvée par un humain avant émission.</li>
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Les totaux sont recalculés de façon déterministe (HT, TVA, TTC) et ne dépendent jamais de la lecture automatique.</li>
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Chaque opération est inscrite au journal d'audit avec son auteur (journal non modifiable).</li>
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Le numéro définitif est attribué à l'émission, une seule fois ; une facture émise est immuable.</li>
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Tolérance prix catalogue : ± 10 %. Remise au-delà de 15 % : revue humaine. Taux de TVA standard paramétré : 18 % (à confirmer au Code général des impôts).</li>
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Chaque décision porte sur une version : si la facture a changé entre-temps, l'approbation ou l'émission est refusée.</li>
            <li className="flex gap-2"><ShieldCheck size={15} className="mt-0.5 flex-none text-success-500" /> Quantité facturée différente de la quantité livrée (bon de livraison) : blocage jusqu'à résolution.</li>
          </ul>
        </div>

        <div className="card p-6">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-navy-50 text-navy-600"><Server size={18} /></span>
            <h2 className="font-display font-bold text-navy-900">Connexion backend</h2>
          </div>
          <div className="mt-4 space-y-3 text-sm">
            <div className="flex items-center justify-between border-b border-navy-50 pb-2">
              <span className="flex items-center gap-2 text-navy-500"><Server size={14} /> API FastAPI</span>
              <span className={`badge ${status === 'ready' ? 'bg-success-50 text-success-700' : 'bg-danger-50 text-danger-600'}`}>
                {status === 'ready' ? 'Connectée' : 'Injoignable'}
              </span>
            </div>
            <div className="flex items-center justify-between border-b border-navy-50 pb-2">
              <span className="flex items-center gap-2 text-navy-500"><Database size={14} /> Base de données</span>
              <span className="font-mono text-xs text-navy-700">SQLite · {health?.db ?? '—'}</span>
            </div>
            <div className="flex items-center justify-between border-b border-navy-50 pb-2">
              <span className="flex items-center gap-2 text-navy-500"><ScanText size={14} /> Extraction</span>
              <span className="font-medium text-navy-800">
                {health?.extraction === 'regles'
                  ? 'Règles déterministes seules'
                  : health?.extraction === 'ollama'
                    ? 'Modèle local seul (évaluation)'
                    : 'Règles, puis modèle local pour ce qu’elles n’ont pas lu'}
              </span>
            </div>
            {health?.modele && (
              <div className="flex items-center justify-between border-b border-navy-50 pb-2">
                <span className="flex items-center gap-2 text-navy-500"><Cpu size={14} /> Modèle local (Ollama)</span>
                <span className={`badge ${health.modele.disponible ? 'bg-success-50 text-success-700' : 'bg-navy-100 text-navy-600'}`}>
                  {health.modele.modele} · {health.modele.disponible ? 'prêt' : health.modele.detail}
                </span>
              </div>
            )}
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-navy-500"><ScanText size={14} /> OCR des PDF scannés</span>
              <span className={`badge ${health?.ocr ? 'bg-success-50 text-success-700' : 'bg-navy-100 text-navy-600'}`}>
                {health?.ocr ? 'Disponible (RapidOCR)' : 'Non installé (optionnel)'}
              </span>
            </div>
          </div>
        </div>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-teal-100 bg-teal-50 px-4 py-3 text-xs text-teal-800">
        <Info size={15} className="mt-0.5 flex-none" />
        <span>
          Les données sont stockées par le serveur local (SQLite) et sont 100 % fictives. L'émission et les relances sont simulées :
          aucune facture ni aucun message n'est réellement envoyé.
        </span>
      </div>
    </div>
  );
}
