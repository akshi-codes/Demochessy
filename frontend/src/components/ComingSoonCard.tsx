import { useState } from 'react';
import { X } from 'lucide-react';
import { CountryFlag } from './CountryFlag';

const SEEN_KEY = 'demochessy_derbies_card_seen';

const PREVIEW_MATCHUPS = [
  ['IN', 'US'],
  ['BR', 'AR'],
  ['FR', 'GB'],
] as const;

function wasSeenThisSession(): boolean {
  try {
    return sessionStorage.getItem(SEEN_KEY) === '1';
  } catch {
    return false;
  }
}

export function ComingSoonCard() {
  const [visible, setVisible] = useState<boolean>(() => !wasSeenThisSession());

  if (!visible) {
    return null;
  }

  const handleClose = () => {
    setVisible(false);
    try {
      sessionStorage.setItem(SEEN_KEY, '1');
    } catch {
      // Ignore storage errors in restricted webviews.
    }
  };

  return (
    <div
      role="dialog"
      aria-label="Country vs. Country coming soon"
      className="fixed bottom-4 inset-x-3 sm:left-auto sm:right-5 sm:bottom-5 sm:w-[320px] z-40"
    >
      <div className="relative bg-surface/95 backdrop-blur-md border border-borderline rounded-2xl p-4 shadow-2xl flex flex-col gap-3">
        <button
          type="button"
          onClick={handleClose}
          aria-label="Close announcement"
          className="absolute top-2.5 right-2.5 flex items-center justify-center w-9 h-9 rounded-full text-slate-400 hover:text-white hover:bg-obsidian/80 transition"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="pr-8 flex flex-col gap-1">
          <span className="font-mono text-[10px] uppercase tracking-wider text-champion-crown font-bold">
            Coming soon
          </span>
          <h2 className="font-display font-bold text-base text-slate-50 leading-snug">
            Country vs. Country
          </h2>
          <p className="text-xs text-slate-400 leading-relaxed">
            Direct 1v1 country showdowns unlock once daily traffic grows. Right now it&apos;s defending country vs. the world.
          </p>
        </div>

        <div className="flex items-center justify-between gap-2 bg-obsidian/70 border border-borderline rounded-xl px-2.5 py-2">
          {PREVIEW_MATCHUPS.map(([left, right]) => (
            <div key={`${left}-${right}`} className="flex items-center gap-1 text-[10px] font-mono text-slate-500">
              <CountryFlag code={left} className="w-4 h-3 rounded-[2px]" />
              <span>vs</span>
              <CountryFlag code={right} className="w-4 h-3 rounded-[2px]" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
