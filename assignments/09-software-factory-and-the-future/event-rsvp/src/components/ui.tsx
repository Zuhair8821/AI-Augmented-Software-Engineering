import { CalendarDays, MapPin, Users, Pencil, Trash2, X } from 'lucide-react';
import type { ReactNode } from 'react';

export function Field({
  label,
  error,
  children,
}: {
  label: string;
  error?: string;
  children: ReactNode;
}) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-medium text-ink-800">{label}</span>
      {children}
      {error && <span className="mt-1 block text-sm text-red-700">{error}</span>}
    </label>
  );
}

export const inputClass =
  'w-full rounded-lg border border-ink-200 bg-white px-3.5 py-2.5 text-ink-900 placeholder:text-ink-400 ' +
  'outline-none transition focus:border-moss-500 focus:ring-2 focus:ring-moss-500/20';

export function Button({
  children,
  onClick,
  type = 'button',
  variant = 'primary',
  disabled,
}: {
  children: ReactNode;
  onClick?: () => void;
  type?: 'button' | 'submit';
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  disabled?: boolean;
}) {
  const variants: Record<string, string> = {
    primary:
      'bg-moss-600 text-white hover:bg-moss-700 shadow-sm disabled:bg-moss-600/50',
    secondary:
      'bg-ink-100 text-ink-800 hover:bg-ink-200 border border-ink-200',
    ghost: 'text-ink-600 hover:bg-ink-100 hover:text-ink-800',
    danger: 'bg-red-700 text-white hover:bg-red-800 shadow-sm',
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2.5 text-sm font-medium transition-colors duration-150 disabled:cursor-not-allowed ${variants[variant]}`}
    >
      {children}
    </button>
  );
}

export function IconBtn({
  label,
  onClick,
  children,
  danger,
}: {
  label: string;
  onClick: () => void;
  children: ReactNode;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className={`rounded-lg p-2 text-ink-500 transition-colors duration-150 hover:bg-ink-100 ${
        danger ? 'hover:text-red-700' : 'hover:text-ink-800'
      }`}
    >
      {children}
    </button>
  );
}

export { CalendarDays, MapPin, Users, Pencil, Trash2, X };

export function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  });
}
