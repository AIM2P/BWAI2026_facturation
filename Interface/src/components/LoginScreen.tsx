import { useState } from 'react';
import { LockKeyhole, LogIn } from 'lucide-react';
import { api } from '@/services/api';

/**
 * Connexion. Les comptes de test (données fictives) sont listés dans le README.
 * Le serveur pose un cookie de session HttpOnly ; le rôle limite les actions possibles.
 */
export default function LoginScreen() {
  const [login, setLogin] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    const err = await api.login(login.trim(), motDePasse);
    setBusy(false);
    if (err) setErreur(err);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-900 px-4">
      <form onSubmit={submit} className="card w-full max-w-sm p-7">
        <div className="flex items-center gap-3">
          <div className="grid h-10 w-10 place-items-center rounded-xl bg-teal-500 font-display text-sm font-extrabold text-white">
            NF
          </div>
          <div>
            <p className="font-display text-base font-extrabold tracking-tight text-navy-900">NOVA FACTURE</p>
            <p className="text-xs text-navy-400">Prototype BWAI 2026 — données fictives</p>
          </div>
        </div>
        <h1 className="mt-6 flex items-center gap-2 font-display text-lg font-bold text-navy-900">
          <LockKeyhole size={18} /> Connexion
        </h1>
        <label className="label mt-4" htmlFor="login">Identifiant</label>
        <input id="login" className="input" autoComplete="username" value={login} onChange={(e) => setLogin(e.target.value)} />
        <label className="label mt-3" htmlFor="mdp">Mot de passe</label>
        <input
          id="mdp"
          type="password"
          className="input"
          autoComplete="current-password"
          value={motDePasse}
          onChange={(e) => setMotDePasse(e.target.value)}
        />
        {erreur && <p className="mt-3 rounded-lg bg-danger-50 px-3 py-2 text-xs text-danger-700">{erreur}</p>}
        <button className="btn-primary mt-5 w-full justify-center" disabled={busy || !login || !motDePasse}>
          <LogIn size={16} /> {busy ? 'Connexion…' : 'Se connecter'}
        </button>
        <div className="mt-4 rounded-lg bg-navy-50 px-3 py-2 text-xs text-navy-600">
          <p className="font-semibold text-navy-700">Comptes de test (fictifs) — identifiant, pas d'adresse e-mail :</p>
          <ul className="mt-1 space-y-0.5">
            <li><code className="font-mono">awa</code> — approbation (responsable) : approuver, émettre, avoirs</li>
            <li><code className="font-mono">koffi</code> — saisie (comptable) : importer, corriger, créer</li>
            <li><code className="font-mono">afi</code> — lecture (audit) : consulter seulement</li>
          </ul>
          <p className="mt-1">Mots de passe : tableau « Comptes de test » du README.</p>
        </div>
      </form>
    </div>
  );
}
