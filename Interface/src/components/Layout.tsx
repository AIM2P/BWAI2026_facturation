import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BellRing,
  Building2,
  FileText,
  FileWarning,
  History,
  Info,
  LayoutDashboard,
  Loader2,
  LogOut,
  Menu,
  RefreshCw,
  ScanText,
  ServerOff,
  Settings,
  ShoppingCart,
  Upload,
  X,
} from 'lucide-react';
import { useSyncStore } from '@/hooks/useSyncStore';
import { api } from '@/services/api';
import LoginScreen from '@/components/LoginScreen';

const nav = [
  { to: '/', label: 'Tableau de bord', icon: LayoutDashboard, end: true },
  { to: '/documents', label: 'Documents', icon: FileText, end: false },
  { to: '/extraction', label: 'Extraction intelligente', icon: ScanText, end: false },
  { to: '/factures', label: 'Factures', icon: ShoppingCart, end: false },
  { to: '/relances', label: 'Relances', icon: BellRing, end: false },
  { to: '/partenaires', label: 'Clients et fournisseurs', icon: Building2, end: false },
  { to: '/produits', label: 'Produits et services', icon: Upload, end: false },
  { to: '/anomalies', label: 'Anomalies', icon: FileWarning, end: false },
  { to: '/audit', label: 'Historique et audit', icon: History, end: false },
  { to: '/parametres', label: 'Paramètres', icon: Settings, end: false },
];

function NavCount({ to, anomalies, relances }: { to: string; anomalies: number; relances: number }) {
  const n = to === '/anomalies' ? anomalies : to === '/relances' ? relances : 0;
  if (n <= 0) return null;
  return (
    <span className={`rounded-full px-2 py-0.5 text-[10px] font-bold text-white ${to === '/anomalies' ? 'bg-danger-500' : 'bg-warning-500'}`}>
      {n}
    </span>
  );
}

function ConnectionScreen({ status }: { status: 'loading' | 'offline' | 'login' }) {
  if (status === 'loading') {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3 text-navy-500">
        <Loader2 size={28} className="animate-spin text-teal-500" />
        <p className="text-sm">Connexion au serveur…</p>
      </div>
    );
  }
  return (
    <div className="mx-auto mt-16 max-w-lg card p-8 text-center">
      <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-danger-50 text-danger-500">
        <ServerOff size={26} />
      </span>
      <h2 className="mt-4 font-display text-lg font-bold text-navy-900">Serveur injoignable</h2>
      <p className="mt-2 text-sm text-navy-500">
        L'interface a besoin du backend Python. Depuis le dossier du projet, lancez :
      </p>
      <code className="mt-3 block rounded-lg bg-navy-900 px-3 py-2 text-left text-xs text-teal-200">
        python -m uvicorn backend.main:app --port 8000
      </code>
      <button className="btn-primary mx-auto mt-5" onClick={() => void api.connect()}>
        <RefreshCw size={15} /> Réessayer
      </button>
    </div>
  );
}

function BannerBar() {
  const banner = useSyncStore(() => api.banner);
  if (!banner) return null;
  const error = banner.kind === 'error';
  return (
    <div
      role={error ? 'alert' : 'status'}
      className={`mb-5 flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
        error ? 'border-danger-100 bg-danger-50 text-danger-700' : 'border-teal-100 bg-teal-50 text-teal-800'
      }`}
    >
      {error ? <AlertTriangle size={17} className="mt-0.5 flex-none" /> : <Info size={17} className="mt-0.5 flex-none" />}
      <span className="flex-1">{banner.text}</span>
      <button className="rounded p-0.5 opacity-70 hover:opacity-100" onClick={() => api.dismissBanner()} title="Fermer">
        <X size={15} />
      </button>
    </div>
  );
}

function Brand() {
  return (
    <div className="flex items-center gap-3">
      <div className="grid h-10 w-10 place-items-center rounded-xl bg-teal-500 font-display text-sm font-extrabold text-white shadow-raised">
        NF
      </div>
      <div>
        <p className="font-display text-base font-extrabold tracking-tight text-white">NOVA FACTURE</p>
        <p className="text-[10px] font-medium uppercase tracking-widest text-navy-300">
          Facturation intelligente
        </p>
      </div>
    </div>
  );
}

export default function Layout() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const anomalies = useSyncStore(() => api.pendingAnomalies().length);
  const relances = useSyncStore(() => api.listReminders().length);
  const status = useSyncStore(() => api.status);
  const user = useSyncStore(() => api.user);
  const initiales = (user?.nom ?? '?').split(' ').map((p) => p[0]).join('').slice(0, 2).toUpperCase();

  useEffect(() => {
    setOpen(false);
  }, [location.pathname]);

  if (status === 'login') return <LoginScreen />;

  return (
    <div className="flex min-h-screen bg-[#f3f5f9]">
      {/* Sidebar desktop */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col bg-navy-900 lg:flex">
        <div className="px-5 py-6">
          <Brand />
        </div>
        <nav className="flex-1 space-y-1 overflow-y-auto px-3 pb-4">
          {nav.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-navy-800 text-white shadow-sm'
                    : 'text-navy-200 hover:bg-navy-800/60 hover:text-white'
                }`
              }
            >
              <Icon size={18} strokeWidth={2} />
              <span className="flex-1">{label}</span>
              <NavCount to={to} anomalies={anomalies} relances={relances} />
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-navy-800 p-4">
          <div className="flex items-center gap-3">
            <div className="grid h-9 w-9 place-items-center rounded-full bg-teal-500/20 text-xs font-bold text-teal-300">
              {initiales}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-white">{user?.nom ?? '—'}</p>
              <p className="truncate text-xs text-navy-300">{user?.roleLibelle ?? ''}</p>
            </div>
            <button
              className="rounded-lg p-2 text-navy-300 transition-colors hover:bg-navy-800 hover:text-white"
              title="Se déconnecter"
              onClick={() => void api.logout()}
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>

      {/* Sidebar mobile */}
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-navy-950/60" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-72 flex-col bg-navy-900 shadow-modal">
            <div className="flex items-center justify-between px-5 py-6">
              <Brand />
              <button className="rounded-lg p-2 text-navy-300 hover:bg-navy-800 hover:text-white" onClick={() => setOpen(false)}>
                <X size={20} />
              </button>
            </div>
            <nav className="flex-1 space-y-1 overflow-y-auto px-3">
              {nav.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                      isActive ? 'bg-navy-800 text-white' : 'text-navy-200 hover:bg-navy-800/60 hover:text-white'
                    }`
                  }
                >
                  <Icon size={18} />
                  <span className="flex-1">{label}</span>
                  <NavCount to={to} anomalies={anomalies} relances={relances} />
                </NavLink>
              ))}
            </nav>
          </aside>
        </div>
      )}

      {/* Contenu */}
      <div className="flex min-w-0 flex-1 flex-col lg:pl-64">
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-navy-100 bg-white/90 px-4 backdrop-blur lg:hidden">
          <button className="rounded-lg p-2 text-navy-700 hover:bg-navy-100" onClick={() => setOpen(true)}>
            <Menu size={20} />
          </button>
          <p className="flex-1 font-display font-extrabold tracking-tight text-navy-900">NOVA FACTURE</p>
          <button className="rounded-lg p-2 text-navy-500 hover:bg-navy-100" title="Se déconnecter" onClick={() => void api.logout()}>
            <LogOut size={18} />
          </button>
        </header>
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          {status === 'ready' ? (
            <>
              <BannerBar />
              <Outlet />
            </>
          ) : (
            <ConnectionScreen status={status} />
          )}
        </main>
        <footer className="border-t border-navy-100 px-4 py-4 text-center text-xs text-navy-400 sm:px-6">
          NOVA FACTURE — Prototype BWAI 2026. Données fictives ; extraction automatique vérifiée par un humain ; émission et relances simulées (aucun envoi réel).
        </footer>
      </div>
    </div>
  );
}
