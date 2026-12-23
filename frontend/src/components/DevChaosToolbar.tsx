import { useState } from 'react';
import { Bug, ChevronDown, ChevronUp, Users } from 'lucide-react';
import { CountryFlag } from './CountryFlag';

const QUICK_COUNTRIES = [
  { code: 'IN', label: 'India' },
  { code: 'US', label: 'USA' },
  { code: 'BR', label: 'Brazil' },
  { code: 'JP', label: 'Japan' },
  { code: 'GB', label: 'UK' },
  { code: 'FR', label: 'France' },
  { code: 'DE', label: 'Germany' },
  { code: 'AU', label: 'Australia' },
] as const;

interface DevChaosToolbarProps {
  currentCountry: string | null;
  activeCountry: string | null;
  devSimEnabled: boolean;
  onSelectCountry: (code: string | null) => void;
  onToggleSim: (enabled: boolean) => void;
}

export function DevChaosToolbar({
  currentCountry,
  activeCountry,
  devSimEnabled,
  onSelectCountry,
  onToggleSim,
}: DevChaosToolbarProps) {
  const [open, setOpen] = useState(false);

  if (import.meta.env.VITE_ALLOW_DEV_TOOLS !== 'true') {
    return null;
  }

  return (
    <div className="w-full max-w-6xl mx-auto mt-2">
      <div className="bg-surface/90 border border-dashed border-amber-500/40 rounded-xl overflow-hidden">
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          className="w-full min-h-[44px] px-3 py-2 flex items-center justify-between gap-2 text-xs font-mono text-amber-300 hover:bg-obsidian/40"
        >
          <span className="inline-flex items-center gap-2">
            <Bug className="w-3.5 h-3.5" />
            DEV CHAOS TOOLBAR
            {devSimEnabled && (
              <span className="px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-200 text-[10px]">
                BOTS ON
              </span>
            )}
          </span>
          {open ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>

        {open && (
          <div className="px-3 pb-3 pt-1 border-t border-borderline flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-slate-400">
                Simulate multi-country crowd votes &amp; blunders every turn:
              </span>
              <button
                type="button"
                onClick={() => onToggleSim(!devSimEnabled)}
                className={`min-h-[44px] inline-flex items-center gap-2 px-3 rounded-lg border text-xs font-mono font-bold transition ${
                  devSimEnabled
                    ? 'bg-amber-500/20 border-amber-400 text-amber-200'
                    : 'bg-obsidian border-borderline text-slate-200 hover:border-slate-500'
                }`}
              >
                <Users className="w-3.5 h-3.5" />
                {devSimEnabled ? 'Stop Simulated Bots' : 'Simulate 30 Bots'}
              </button>
            </div>

            <div className="flex flex-col gap-1.5">
              <span className="text-xs text-slate-400">
                Switch Country Override (active:{' '}
                <strong className="font-mono text-slate-200">{activeCountry ?? 'UN'}</strong>):
              </span>
              <div className="flex flex-wrap gap-1.5">
                {QUICK_COUNTRIES.map((country) => {
                  const selected = currentCountry === country.code;
                  return (
                    <button
                      key={country.code}
                      type="button"
                      onClick={() => onSelectCountry(country.code)}
                      className={`min-h-[38px] inline-flex items-center gap-1.5 px-2.5 rounded-lg border text-xs font-mono transition ${
                        selected
                          ? 'border-champion bg-champion/15 text-white'
                          : 'border-borderline bg-obsidian text-slate-300 hover:border-slate-500'
                      }`}
                    >
                      <CountryFlag code={country.code} label={country.label} className="w-4 h-3 rounded-[2px]" />
                      {country.code}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
