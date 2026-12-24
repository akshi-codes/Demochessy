import { useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import type { MoveRecord } from '../types';

interface MoveStripProps {
  moves: MoveRecord[];
}

export function MoveStrip({ moves }: MoveStripProps) {
  const [expanded, setExpanded] = useState(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  // Keep the latest move scrolled into view when collapsed.
  useEffect(() => {
    if (!expanded && scrollRef.current) {
      scrollRef.current.scrollLeft = scrollRef.current.scrollWidth;
    }
  }, [moves.length, expanded]);

  if (moves.length === 0) {
    return null;
  }

  return (
    <div className="bg-surface border border-borderline rounded-xl px-2 py-1.5 flex flex-col gap-1.5">
      <div className="flex items-center gap-1.5 min-w-0">
        {!expanded ? (
          <div
            ref={scrollRef}
            className="flex-1 min-w-0 flex items-center gap-1 overflow-x-auto no-scrollbar whitespace-nowrap"
          >
            {moves.map((mv) => (
              <span
                key={mv.ply}
                className={`shrink-0 font-mono text-[11px] px-1.5 py-0.5 rounded border ${
                  mv.is_blunder
                    ? 'border-urgent/60 bg-urgent/15 text-red-200'
                    : mv.team === 'CHAMPION'
                      ? 'border-borderline bg-obsidian text-champion'
                      : 'border-borderline bg-obsidian text-world'
                }`}
              >
                {mv.ply % 2 === 1 ? `${Math.ceil(mv.ply / 2)}.` : ''}
                {mv.san}
                {mv.is_blunder ? '??' : ''}
              </span>
            ))}
          </div>
        ) : (
          <span className="flex-1 font-mono text-[11px] text-slate-400 px-1">
            {moves.length} moves
          </span>
        )}

        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          aria-label={expanded ? 'Collapse move history' : 'Expand move history'}
          className="shrink-0 flex items-center justify-center w-8 h-7 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-obsidian/80 transition"
        >
          {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
        </button>
      </div>

      {expanded && (
        <div className="flex flex-wrap gap-1 max-h-36 overflow-y-auto pt-1 border-t border-borderline">
          {moves.map((mv) => (
            <span
              key={mv.ply}
              className={`font-mono text-[11px] px-1.5 py-0.5 rounded border ${
                mv.is_blunder
                  ? 'border-urgent/60 bg-urgent/15 text-red-200'
                  : mv.team === 'CHAMPION'
                    ? 'border-borderline bg-obsidian text-champion'
                    : 'border-borderline bg-obsidian text-world'
              }`}
            >
              {mv.ply % 2 === 1 ? `${Math.ceil(mv.ply / 2)}.` : ''}
              {mv.san}
              {mv.is_blunder ? '??' : ''}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
