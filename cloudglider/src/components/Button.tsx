import type { ButtonHTMLAttributes } from 'react';
import clsx from 'clsx';

interface Props extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading,
  className,
  children,
  disabled,
  ...rest
}: Props) {
  return (
    <button
      {...rest}
      disabled={disabled || loading}
      className={clsx(
        'inline-flex items-center justify-center gap-2 font-medium rounded-lg transition-all focus:outline-none focus:ring-2 focus:ring-offset-1',
        size === 'sm' && 'px-3 py-1.5 text-sm',
        size === 'md' && 'px-4 py-2 text-sm',
        size === 'lg' && 'px-6 py-2.5 text-base',
        variant === 'primary' &&
          'bg-brand-600 text-white hover:bg-brand-700 focus:ring-brand-500 disabled:opacity-50',
        variant === 'secondary' &&
          'bg-white text-gray-700 border border-gray-300 hover:bg-gray-50 focus:ring-brand-400 disabled:opacity-50',
        variant === 'ghost' &&
          'text-brand-600 hover:bg-brand-50 focus:ring-brand-400 disabled:opacity-50',
        variant === 'danger' &&
          'bg-red-600 text-white hover:bg-red-700 focus:ring-red-400 disabled:opacity-50',
        className,
      )}
    >
      {loading && (
        <span className="w-4 h-4 border-2 border-current border-t-transparent rounded-full animate-spin" />
      )}
      {children}
    </button>
  );
}
