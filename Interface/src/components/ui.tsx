import type { ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react';
import type { ExtractionConfidence } from '@/types/models';

export function ConfidenceBadge({ level, message }: { level: ExtractionConfidence; message?: string }) {
  const map = {
    valide: { icon: CheckCircle2, cls: 'text-success-500 bg-success-50', label: 'Validé' },
    a_verifier: { icon: AlertTriangle, cls: 'text-warning-500 bg-warning-50', label: 'À vérifier' },
    incoherent: { icon: XCircle, cls: 'text-danger-500 bg-danger-50', label: 'Incohérent' },
  } as const;
  const { icon: Icon, cls, label } = map[level];
  return (
    <span
      title={message ?? label}
      className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${cls}`}
    >
      <Icon size={12} />
      {label}
    </span>
  );
}

export function StatutBadge({ statut, label, style }: { statut?: string; label: string; style: string }) {
  return (
    <span className={`badge ${style}`} data-statut={statut}>
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />
      {label}
    </span>
  );
}

export function EmptyState({ icon, title, description, action }: { icon: ReactNode; title: string; description: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-navy-200 bg-white py-16 text-center">
      <div className="grid h-14 w-14 place-items-center rounded-full bg-navy-50 text-navy-400">{icon}</div>
      <div>
        <p className="font-display font-semibold text-navy-800">{title}</p>
        <p className="mx-auto mt-1 max-w-sm text-sm text-navy-500">{description}</p>
      </div>
      {action}
    </div>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-navy-900">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-navy-500">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function Field({
  label,
  children,
  badge,
}: {
  label: string;
  children: ReactNode;
  badge?: ReactNode;
}) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between gap-2">
        <span className="text-xs font-semibold text-navy-600">{label}</span>
        {badge}
      </div>
      {children}
    </div>
  );
}
