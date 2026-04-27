import type { ReactNode } from 'react';
import { StepNav } from './StepNav';

interface Props {
  step: number;
  title: string;
  subtitle?: string;
  children: ReactNode;
  actions?: ReactNode;
}

export function Layout({ step, title, subtitle, children, actions }: Props) {
  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      {/* Top bar */}
      <header className="bg-white border-b border-gray-200 px-6 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 bg-brand-600 rounded-lg flex items-center justify-center">
            <span className="text-white text-xs font-bold">CG</span>
          </div>
          <span className="font-semibold text-gray-900 text-sm">CloudGlider</span>
          <span className="text-gray-300 text-sm">|</span>
          <span className="text-gray-500 text-sm">Crypto Tax Subledger</span>
        </div>
        <StepNav current={step} />
      </header>

      {/* Content */}
      <main className="flex-1 px-6 py-8 max-w-5xl mx-auto w-full">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
          {subtitle && <p className="mt-1 text-gray-500 text-sm">{subtitle}</p>}
        </div>
        {children}
      </main>

      {/* Footer actions */}
      {actions && (
        <footer className="bg-white border-t border-gray-200 px-6 py-4">
          <div className="max-w-5xl mx-auto flex justify-end gap-3">
            {actions}
          </div>
        </footer>
      )}
    </div>
  );
}
