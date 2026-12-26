import { useState } from 'react';
import { Users, X } from 'lucide-react';
import { CountryFlag } from './CountryFlag';

const SEEN_KEY = 'demochessy_welcome_seen_v1';

const PREVIEW_MATCHUPS = [
  ['IN', 'US'],
  ['BR', 'AR'],
  ['FR', 'GB'],
] as const;

function wasSeen(): boolean {
  try {
    return localStorage.getItem(SEEN_KEY) === '1';
  } catch {
    return false;
  }
}

function markSeen(): void {
  try {
    localStorage.setItem(SEEN_KEY, '1');
  } catch {
    // Ignore storage errors in restricted webviews.
  }
}

export function ComingSoonCard() {
  const [visible, setVisible] = useState<boolean>(() => !wasSeen());

  if (!visible) {
    return null;
  }

  const handleClose = () => {
    markSeen();
    setVisible(false);
  };

  return (
    <div
      role="dialog"
      aria-label="How to play and Country vs. Country coming soon"
      className="fixed bottom-4 inset-x-3 sm:left-auto sm:right-5 sm:bottom-5 sm:w-[330px] z-40"
    >
      <div className="relative bg-surface/95 backdrop-blur-md border border-borderline rounded-2xl overflow-hidden shadow-2xl p-4 flex flex-col gap-3">
        <button
          type="button"
          onClick={handleClose}
          aria-label="Close"
          className="absolute top-2.5 right-2.5 flex items-center justify-center w-8 h-8 rounded-full text-slate-400 hover:text-white hover:bg-obsidian/80 transition"
        >
          <X className="w-4 h-4" />
        </button>

        {/* How to play */}
        <div className="pr-7 flex flex-col gap-1.5">
          <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400 font-semibold">
            How to play
          </span>
          <ul className="text-xs text-slate-200 leading-relaxed flex flex-col gap-1 list-disc list-inside">
            <li>Defending country (<span className="font-semibold text-white">White</span>) vs. The World (<span className="font-semibold text-slate-300">Black</span>).</li>
            <li><span className="font-mono text-white">10s</span> turns — tap or drag a legal move to vote.</li>
            <li>Defeat the defending country to crown yours next.</li>
          </ul>
          <p className="inline-flex items-center gap-1 text-[11px] text-slate-400 pt-0.5">
            <Users className="w-3 h-3 shrink-0" aria-hidden="true" />
            <span>Header numbers show players online, not score.</span>
          </p>
        </div>

        {/* Country vs. Country coming soon */}
        <div className="border-t border-borderline pt-2.5 flex flex-col gap-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[10px] uppercase tracking-wider text-slate-400 font-semibold">
              Coming soon
            </span>
            <span className="text-xs font-display font-bold text-slate-100">
              Country vs. Country
            </span>
          </div>
          <div className="flex items-center justify-between gap-2 bg-obsidian/70 border border-borderline rounded-xl px-2.5 py-1.5">
            {PREVIEW_MATCHUPS.map(([left, right]) => (
              <div key={`${left}-${right}`} className="flex items-center gap-1 text-[10px] font-mono text-slate-400">
                <CountryFlag code={left} className="w-4 h-3 rounded-[2px]" />
                <span>vs</span>
                <CountryFlag code={right} className="w-4 h-3 rounded-[2px]" />
              </div>
            ))}
          </div>
        </div>

        <button
          type="button"
          onClick={handleClose}
          className="w-full py-2 rounded-xl bg-slate-100 hover:bg-white text-obsidian font-semibold text-xs transition"
        >
          Got it
        </button>
      </div>
    </div>
  );
}
