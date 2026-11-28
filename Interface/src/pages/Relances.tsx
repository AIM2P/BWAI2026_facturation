import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BellRing, CheckCheck, CircleDollarSign, Clock, Send } from 'lucide-react';
import { EmptyState, PageHeader } from '@/components/ui';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import { formatDate, formatDateTime, formatMontant } from '@/lib/format';
import type { Reminder } from '@/types/models';

const NIVEAUX: Record<Reminder['niveau'], { label: string; style: string; plage: string }> = {
  1: { label: 'Niveau 1 · Courtois', style: 'bg-teal-50 text-teal-700', plage: 'J+1 à J+14' },
  2: { label: 'Niveau 2 · Ferme', style: 'bg-warning-50 text-warning-700', plage: 'J+15 à J+29' },
  3: { label: 'Niveau 3 · Dernier avis', style: 'bg-danger-50 text-danger-600', plage: 'J+30 et plus' },
};

export default function Relances() {
  const relances = useSyncStore(() => api.listReminders());
  const [selection, setSelection] = useState<string | null>(null);
  const [texte, setTexte] = useState('');
  const [busy, setBusy] = useState(false);

  const courante = useMemo(
    () => relances.find((r) => r.invoiceId === selection) ?? relances[0],
    [relances, selection]
  );

  // Le brouillon proposé est rechargé quand on change de facture (pas à chaque rafraîchissement).
  useEffect(() => {
    setTexte(courante?.brouillon ?? '');
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [courante?.invoiceId, courante?.niveau]);

  const encours = relances.reduce((s, r) => s + r.montantTTC, 0);
  const parNiveau = (n: number) => relances.filter((r) => r.niveau === n).length;

  const approuver = async () => {
    if (!courante) return;
    setBusy(true);
    await api.approveReminder(courante.invoiceId, texte);
    setBusy(false);
  };

  const payer = async () => {
    if (!courante) return;
    setBusy(true);
    await api.recordPayment(courante.invoiceId, 'mobile_money');
    setSelection(null);
    setBusy(false);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Relances d'impayés"
        description="Factures émises, non payées et échues, montant dû diminué des avoirs. Le niveau de relance est calculé selon le retard ; chaque brouillon est relu, modifiable et doit être approuvé par un humain. Aucun message n'est réellement envoyé."
      />

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <div className="card p-5">
          <p className="text-xs font-semibold uppercase tracking-wider text-navy-500">Encours échu</p>
          <p className="mt-2 font-display text-2xl font-bold text-navy-900">{formatMontant(encours)}</p>
          <p className="text-xs text-navy-400">{relances.length} facture{relances.length > 1 ? 's' : ''}</p>
        </div>
        {([1, 2, 3] as const).map((n) => (
          <div key={n} className="card p-5">
            <span className={`badge ${NIVEAUX[n].style}`}>{NIVEAUX[n].label}</span>
            <p className="mt-2 font-display text-2xl font-bold text-navy-900">{parNiveau(n)}</p>
            <p className="text-xs text-navy-400">{NIVEAUX[n].plage}</p>
          </div>
        ))}
      </div>

      {relances.length === 0 || !courante ? (
        <EmptyState
          icon={<CheckCheck size={26} />}
          title="Aucune relance due"
          description="Toutes les factures émises sont payées ou non échues."
        />
      ) : (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
          <ul className="space-y-2 xl:col-span-2">
            {relances.map((r) => {
              const actif = r.invoiceId === courante.invoiceId;
              return (
                <li key={r.invoiceId}>
                  <button
                    onClick={() => setSelection(r.invoiceId)}
                    className={`card flex w-full items-start gap-3 p-4 text-left transition-colors ${
                      actif ? 'border-teal-300 bg-teal-50/40' : 'hover:border-navy-200'
                    }`}
                  >
                    <span className="grid h-9 w-9 flex-none place-items-center rounded-lg bg-navy-50 text-navy-500">
                      <BellRing size={16} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-navy-800">{r.numero}</span>
                        <span className={`badge ${NIVEAUX[r.niveau].style}`}>N{r.niveau}</span>
                      </span>
                      <span className="block truncate text-sm text-navy-600">{r.clientNom}</span>
                      <span className="text-xs text-navy-400">
                        {formatMontant(r.montantTTC)} · échue le {formatDate(r.dateEcheance)} · {r.joursRetard} j de retard
                      </span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>

          <div className="card p-5 xl:col-span-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-display text-lg font-bold text-navy-900">
                  <Link to={`/factures/${courante.invoiceId}`} className="hover:text-teal-600">{courante.numero}</Link>
                </h2>
                <p className="text-sm text-navy-500">
                  {courante.clientNom} — reste dû {formatMontant(courante.montantTTC)} TTC (avoirs déduits)
                </p>
              </div>
              <span className={`badge ${NIVEAUX[courante.niveau].style}`}>
                {NIVEAUX[courante.niveau].label} · {courante.joursRetard} j
              </span>
            </div>

            {courante.derniereRelance && (
              <p className="mt-3 flex items-center gap-2 rounded-lg bg-navy-50 px-3 py-2 text-xs text-navy-600">
                <Clock size={13} /> Dernière relance approuvée : niveau {courante.derniereRelance.niveau}, le{' '}
                {formatDateTime(courante.derniereRelance.date)} par {courante.derniereRelance.utilisateur}
              </p>
            )}

            <label className="label mt-4">
              Brouillon ({courante.source === 'ollama' ? 'rédigé par le modèle local' : 'gabarit déterministe'}) — modifiable avant approbation
            </label>
            <textarea
              className="input min-h-[260px] font-mono text-xs leading-relaxed"
              value={texte}
              onChange={(e) => setTexte(e.target.value)}
            />
            <p className="mt-2 text-[11px] text-navy-400">
              Le montant et le numéro sont insérés par le serveur à partir de la facture émise ; rien n'est inventé.
            </p>

            <div className="mt-4 flex flex-wrap justify-end gap-2">
              <button className="btn-outline" disabled={busy} onClick={payer}>
                <CircleDollarSign size={15} /> Marquer payée
              </button>
              <button className="btn-accent" disabled={busy || !texte.trim()} onClick={approuver}>
                <Send size={15} /> Approuver la relance (envoi simulé)
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
