import * as Flags from 'country-flag-icons/react/3x2';
import type { ComponentType, SVGProps } from 'react';
import { EarthIcon } from './EarthIcon';

type FlagComponent = ComponentType<SVGProps<SVGSVGElement> & { title?: string }>;

const FLAG_MAP = Flags as unknown as Record<string, FlagComponent | undefined>;

interface CountryFlagProps {
  code: string;
  label?: string;
  className?: string;
}

export function CountryFlag({ code, label, className = 'w-5 h-3.5 rounded-[2px] shrink-0' }: CountryFlagProps) {
  const upper = code?.trim().toUpperCase();
  const FlagSvg = upper && upper !== 'UN' ? FLAG_MAP[upper] : undefined;

  if (!FlagSvg) {
    return (
      <EarthIcon
        label={label ?? 'International'}
        className="w-3.5 h-3.5 shrink-0"
      />
    );
  }

  return <FlagSvg title={label ?? upper} className={`inline-block object-cover shadow-sm ${className}`} />;
}
