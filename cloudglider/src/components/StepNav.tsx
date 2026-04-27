import clsx from 'clsx';
import { Check } from 'lucide-react';

const STEPS = [
  { id: 1, label: 'Import' },
  { id: 2, label: 'GL Mapping' },
  { id: 3, label: 'Tax Dashboard' },
  { id: 4, label: 'Recommendations' },
  { id: 5, label: 'Export' },
];

interface Props {
  current: number;
}

export function StepNav({ current }: Props) {
  return (
    <nav className="flex items-center gap-0">
      {STEPS.map((step, i) => {
        const done = step.id < current;
        const active = step.id === current;
        return (
          <div key={step.id} className="flex items-center">
            <div className="flex flex-col items-center">
              <div
                className={clsx(
                  'w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold transition-colors',
                  done && 'bg-brand-600 text-white',
                  active && 'bg-brand-600 text-white ring-4 ring-brand-100',
                  !done && !active && 'bg-gray-100 text-gray-400',
                )}
              >
                {done ? <Check size={14} /> : step.id}
              </div>
              <span
                className={clsx(
                  'mt-1 text-xs font-medium whitespace-nowrap',
                  active ? 'text-brand-700' : done ? 'text-brand-500' : 'text-gray-400',
                )}
              >
                {step.label}
              </span>
            </div>
            {i < STEPS.length - 1 && (
              <div
                className={clsx(
                  'h-0.5 w-12 mx-1 mb-4 transition-colors',
                  done ? 'bg-brand-400' : 'bg-gray-200',
                )}
              />
            )}
          </div>
        );
      })}
    </nav>
  );
}
