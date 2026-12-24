import type { PromoPiece, PromotionPoll } from '../types';
import { ChessPieceIcon } from './ChessPieceIcon';

const PIECES: { code: PromoPiece; label: string }[] = [
  { code: 'q', label: 'Queen' },
  { code: 'r', label: 'Rook' },
  { code: 'b', label: 'Bishop' },
  { code: 'n', label: 'Knight' },
];

interface PromotionPollBarProps {
  poll: PromotionPoll;
  canVote: boolean;
  myVote: PromoPiece | null;
  onVote: (piece: PromoPiece) => void;
}

export function PromotionPollBar({ poll, canVote, myVote, onVote }: PromotionPollBarProps) {
  const pieceColor: 'w' | 'b' = poll.team === 'CHAMPION' ? 'w' : 'b';
  const accentBg = poll.team === 'CHAMPION' ? 'bg-slate-100/20' : 'bg-slate-400/20';
  const accentBorder = poll.team === 'CHAMPION' ? 'border-slate-100/80' : 'border-slate-400/80';

  return (
    <section className="bg-surface border border-borderline rounded-xl p-2.5 flex flex-col gap-2">
      <div className="flex items-center justify-between text-xs px-0.5">
        <span className="font-mono text-slate-300">
          {canVote ? 'Next promotion' : `${poll.team === 'CHAMPION' ? 'White' : 'Black'} promo poll`}
        </span>
        <span className="font-mono text-[11px] text-slate-500">{poll.total_votes}v</span>
      </div>

      <div className="grid grid-cols-4 gap-1.5">
        {PIECES.map(({ code, label }) => {
          const count = poll.options[code] ?? 0;
          const pct = poll.total_votes > 0 ? Math.round((count / poll.total_votes) * 100) : 0;
          const isLeading = poll.total_votes > 0 && poll.leading === code;
          const isMine = myVote === code;

          return (
            <button
              key={code}
              type="button"
              disabled={!canVote}
              aria-label={`Vote promote to ${label}`}
              onClick={() => onVote(code)}
              className={`relative min-h-[54px] rounded-lg border overflow-hidden flex flex-col items-center justify-center gap-0.5 transition ${
                isMine || isLeading
                  ? `${accentBorder} bg-obsidian`
                  : 'border-borderline bg-obsidian/60 hover:border-slate-500 disabled:hover:border-borderline'
              } ${canVote ? 'cursor-pointer active:scale-95' : 'cursor-default'}`}
            >
              <div
                className={`absolute inset-x-0 bottom-0 transition-[height] duration-200 ${accentBg}`}
                style={{ height: `${pct}%` }}
              />
              <div className="relative z-10">
                <ChessPieceIcon piece={code} color={pieceColor} className="w-7 h-7" />
              </div>
              <span className="relative z-10 font-mono text-[10px] text-slate-300">{count}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
