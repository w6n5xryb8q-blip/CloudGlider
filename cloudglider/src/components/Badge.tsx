import clsx from 'clsx';

interface Props {
  label: string;
  color?: 'green' | 'yellow' | 'red' | 'blue' | 'gray' | 'purple';
}

const COLOR_MAP = {
  green: 'bg-green-100 text-green-800',
  yellow: 'bg-yellow-100 text-yellow-800',
  red: 'bg-red-100 text-red-800',
  blue: 'bg-blue-100 text-blue-800',
  gray: 'bg-gray-100 text-gray-700',
  purple: 'bg-purple-100 text-purple-800',
};

export function Badge({ label, color = 'gray' }: Props) {
  return (
    <span className={clsx('inline-flex items-center px-2 py-0.5 rounded text-xs font-medium', COLOR_MAP[color])}>
      {label}
    </span>
  );
}
