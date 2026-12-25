import { useEffect, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronUp } from 'lucide-react';
import type { MoveRecord } from '../types';

interface MoveStripProps {
  moves: MoveRecord[];
}

interface MovePair {
  moveNumber: number;
  white: MoveRecord | null;
  black: MoveRecord | null;
}

function groupMovePairs(moves: MoveRecord[]): MovePair[] {
  const byNumber = new Map<number, MovePair>();
  for (const mv of moves) {
    const moveNumber = Math.ceil(mv.ply / 2);
    let pair = byNumber.get(moveNumber);
    if (!pair) {
      pair = { moveNumber, white: null, black: null };
      byNumber.set(moveNumber, pair);
    }
    if (mv.ply % 2 === 1) {
      pair.white = mv;
    } else {
      pair.black = mv;
    }
  }
  return Array.from(byNumber.values()).sort((a, b) => a.moveNumber - b.moveNumber);
}

function MovePairBox({ pair }: { pair: MovePair }) {
  return (
    <span className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-slate-200/80 bg-obsidian/90 px-1 py-0.5 font-mono text-[11px]">
      <span className="text-[10px] text-slate-400 pl-0.5">{pair.moveNumber}.</span>
      {pair.white && (
        <span className="rounded px-1.5 py-0.5 bg-slate-100 text-slate-950 font-semibold leading-none">
          {pair.white.san}
        </span>
      )}
      {pair.black && (
        <span className="rounded px-1.5 py-0.5 bg-zinc-900 text-slate-100 border border-zinc-600 font-medium leading-none">
          {pair.black.san}
        </span>
      )}
    </span>
  );
}

export function MoveStrip({ moves }: MoveStripProps) {
  const [expanded, setExpanded] = useState(false);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  const pairs = useMemo(() => groupMovePairs(moves), [moves]);

  // Keep the latest move pair scrolled into view when collapsed.
  useEffect(() => {
    if (!expanded && scrollRef.current) {
      scrollRef.current.scrollLeft = scrollRef.current.scrollWidth;
    }
  }, [pairs.length, expanded]);

  if (pairs.length === 0) {
    return null;
  }

  return (
    <div className="bg-surface border border-borderline rounded-xl px-2 py-1.5 flex flex-col gap-1.5">
      <div className="flex items-center gap-1.5 min-w-0">
        {!expanded ? (
          <div
            ref={scrollRef}
            className="flex-1 min-w-0 flex items-center gap-1.5 overflow-x-auto no-scrollbar whitespace-nowrap"
          >
            {pairs.map((pair) => (
              <MovePairBox key={pair.moveNumber} pair={pair} />
            ))}
          </div>
        ) : (
          <span className="flex-1 font-mono text-[11px] text-slate-400 px-1">
            {pairs.length} {pairs.length === 1 ? 'move' : 'moves'}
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
        <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto pt-1.5 border-t border-borderline">
          {pairs.map((pair) => (
            <MovePairBox key={pair.moveNumber} pair={pair} />
          ))}
        </div>
      )}
    </div>
  );
}
