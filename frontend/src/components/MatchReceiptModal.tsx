import { useCallback, useEffect, useRef, useState } from 'react';
import { Chessboard } from 'react-chessboard';
import { toBlob } from 'html-to-image';
import { Check, Copy, Download, Eye, Share2, Sparkles, Trophy, X } from 'lucide-react';
import type { MatchReceipt } from '../types';
import { CUSTOM_CHESS_PIECES } from '../utils/customPieces';
import { formatGameLabel, formatTermination } from '../utils/evalFormat';
import { CountryFlag } from './CountryFlag';
import { SupportStrip } from './SupportStrip';

interface MatchReceiptModalProps {
  receipt: MatchReceipt;
  remainingMs: number;
  cooldownDurationMs: number;
  syncRate: number;
  syncVotesCast: number;
  userCountry: string | null;
}

export function MatchReceiptModal({
  receipt,
  remainingMs,
  cooldownDurationMs,
  syncRate,
  syncVotesCast,
  userCountry,
}: MatchReceiptModalProps) {
  const cardRef = useRef<HTMLDivElement | null>(null);
  const [dismissed, setDismissed] = useState(false);
  const [busyAction, setBusyAction] = useState<'download' | 'copy' | 'share' | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [canNativeShare, setCanNativeShare] = useState(false);

  useEffect(() => {
    setDismissed(false);
    setFeedback(null);
  }, [receipt.game_id]);

  useEffect(() => {
    if (typeof navigator !== 'undefined' && typeof navigator.share === 'function' && typeof navigator.canShare === 'function') {
      try {
        const probe = new File([''], 'demochessy.png', { type: 'image/png' });
        setCanNativeShare(navigator.canShare({ files: [probe] }));
      } catch {
        setCanNativeShare(false);
      }
    }
  }, []);

  const flashFeedback = useCallback((text: string) => {
    setFeedback(text);
    window.setTimeout(() => {
      setFeedback((curr) => (curr === text ? null : curr));
    }, 3500);
  }, []);

  const renderCardBlob = useCallback(async (): Promise<Blob> => {
    const node = cardRef.current;
    if (!node) {
      throw new Error('Receipt card not ready.');
    }
    if (typeof document !== 'undefined' && document.fonts?.ready) {
      await document.fonts.ready;
    }
    const blob = await toBlob(node, {
      pixelRatio: 2,
      backgroundColor: '#0B0E14',
      cacheBust: false,
    });
    if (!blob) {
      throw new Error('Failed to render receipt PNG.');
    }
    return blob;
  }, []);

  const isDraw = receipt.winner === 'DRAW';
  const isNewRecord =
    !isDraw &&
    !receipt.next_champion.crowned &&
    receipt.next_champion.reign_wins > 0 &&
    receipt.next_champion.reign_wins === receipt.next_champion.best_reign;

  const headline = isDraw
    ? `Draw · ${formatTermination(receipt.termination)}`
    : receipt.next_champion.crowned
      ? `${receipt.next_champion.name} beat ${receipt.previous_champion.name} in ${receipt.total_moves}`
      : `${receipt.next_champion.name} defends · ${receipt.next_champion.reign_wins}W`;

  const gameUrl =
    typeof window !== 'undefined' && window.location.origin.startsWith('https://')
      ? window.location.origin
      : 'https://demochessy.akshayshet.in';
  const gameDisplayHost = gameUrl.replace(/^https?:\/\//, '');

  const tweetText = (() => {
    const resultLine = isDraw
      ? `${formatGameLabel(receipt.game_id)} ended in a draw (${formatTermination(receipt.termination)}) after ${receipt.total_moves} moves.`
      : receipt.next_champion.crowned
        ? `${receipt.next_champion.name} just dethroned ${receipt.previous_champion.name} in ${receipt.total_moves} moves!`
        : `${receipt.next_champion.name} just defended their crown (${receipt.next_champion.reign_wins}W streak) in ${receipt.total_moves} moves!`;
    const statsParts: string[] = [];
    if (receipt.mvp_country) {
      statsParts.push(`MVP: ${receipt.mvp_country.name} (${receipt.mvp_country.share_pct}%)`);
    }
    if (syncVotesCast > 0) {
      statsParts.push(`My sync: ${syncRate}%`);
    }
    const ctaLine = receipt.next_champion.crowned
      ? `Come help the world take down ${receipt.next_champion.name} in the next live 10s game:`
      : `Come vote in the next live 10s game on Demochessy:`;
    return [
      resultLine,
      statsParts.join(' · '),
      `${ctaLine} ${gameUrl}`,
    ]
      .filter(Boolean)
      .join('\n');
  })();

  const shareOnXUrl = `https://twitter.com/intent/tweet?text=${encodeURIComponent(tweetText)}`;

  const handleDownload = async () => {
    setBusyAction('download');
    try {
      const blob = await renderCardBlob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `demochessy-${receipt.game_id.toLowerCase()}.png`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      flashFeedback('Saved! Attach it to your X post.');
    } catch {
      flashFeedback('Could not export PNG in this browser.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleCopy = async () => {
    setBusyAction('copy');
    try {
      if (typeof ClipboardItem === 'undefined' || !navigator.clipboard?.write) {
        throw new Error('Clipboard image API unavailable.');
      }
      const blob = await renderCardBlob();
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
      flashFeedback('Copied PNG! Paste directly into X.');
    } catch {
      flashFeedback('Copy unavailable — use Download PNG instead.');
    } finally {
      setBusyAction(null);
    }
  };

  const handleNativeShare = async () => {
    setBusyAction('share');
    try {
      const blob = await renderCardBlob();
      const file = new File([blob], `demochessy-${receipt.game_id.toLowerCase()}.png`, {
        type: 'image/png',
      });
      await navigator.share({
        title: `Demochessy ${formatGameLabel(receipt.game_id)}`,
        text: tweetText,
        files: [file],
      });
    } catch (err) {
      if ((err as Error)?.name !== 'AbortError') {
        flashFeedback('Share cancelled or unsupported.');
      }
    } finally {
      setBusyAction(null);
    }
  };

  const cooldownPct = Math.max(0, Math.min(100, (remainingMs / Math.max(1, cooldownDurationMs)) * 100));
  const secondsLeft = Math.max(0, Math.ceil(remainingMs / 1000));

  if (dismissed) {
    return (
      <button
        type="button"
        onClick={() => setDismissed(false)}
        className="fixed bottom-4 right-4 z-40 min-h-[44px] inline-flex items-center gap-2 px-4 rounded-full bg-surface border border-champion-crown/70 text-xs font-mono font-bold text-champion-crown shadow-2xl hover:bg-obsidian"
      >
        <Trophy className="w-4 h-4" />
        View Receipt ({secondsLeft}s)
      </button>
    );
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`Match receipt for ${receipt.game_id}`}
      className="fixed inset-0 z-50 bg-obsidian/80 backdrop-blur-sm flex items-end sm:items-center justify-center p-2 sm:p-4 overflow-y-auto"
    >
      <div className="w-full max-w-lg bg-surface border border-borderline rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[94dvh]">
        {/* Cooldown progress bar */}
        <div className="h-1.5 w-full bg-borderline overflow-hidden shrink-0">
          <div
            className="h-full bg-champion-crown transition-[width] duration-75 ease-linear"
            style={{ width: `${cooldownPct}%` }}
          />
        </div>

        {/* Top Modal Controls */}
        <div className="flex items-center justify-between gap-2 px-3 sm:px-4 py-2 border-b border-borderline shrink-0">
          <span className="font-mono text-xs text-champion-crown">
            Next match starting in {secondsLeft}s
          </span>
          <button
            type="button"
            onClick={() => setDismissed(true)}
            className="min-h-[36px] inline-flex items-center gap-1.5 px-2.5 rounded-lg text-xs text-slate-300 hover:text-white hover:bg-obsidian/80"
          >
            <Eye className="w-3.5 h-3.5" />
            Peek Board
            <X className="w-3.5 h-3.5" />
          </button>
        </div>

        {/* Scrollable Exportable Receipt Card (compact so SupportStrip fits cleanly on phone) */}
        <div className="p-2.5 sm:p-3.5 overflow-y-auto">
          <div
            ref={cardRef}
            className="rounded-xl border border-borderline bg-obsidian p-3 flex flex-col gap-2.5"
          >
            {/* Card Header */}
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-baseline gap-2">
                <span className="font-display font-extrabold tracking-[-0.04em] text-sm sm:text-base leading-none">
                  <span className="text-slate-50">Demo</span>
                  <span className="text-champion italic">chessy</span>
                </span>
                <span className="font-mono text-[10px] text-slate-500">
                  {formatGameLabel(receipt.game_id)}
                </span>
              </div>
              {isNewRecord && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-champion-crown/20 border border-champion-crown/60 text-[10px] font-mono font-bold text-champion-crown">
                  <Sparkles className="w-3 h-3" />
                  RECORD
                </span>
              )}
            </div>

            {/* Headline */}
            <h2 className="text-base sm:text-lg font-bold tracking-tight leading-snug text-slate-50">
              {headline}
            </h2>

            {/* Final Mini-Board + Champion Badge */}
            <div className="grid grid-cols-[100px_1fr] sm:grid-cols-[118px_1fr] gap-2.5 items-center">
              <div className="w-[100px] sm:w-[118px] aspect-square rounded-lg overflow-hidden border border-borderline pointer-events-none">
                <Chessboard
                  id={`receipt-board-${receipt.game_id}`}
                  position={receipt.final_fen}
                  arePiecesDraggable={false}
                  customDarkSquareStyle={{ backgroundColor: '#36404F' }}
                  customLightSquareStyle={{ backgroundColor: '#5F6B7C' }}
                  customPieces={CUSTOM_CHESS_PIECES}
                  animationDuration={0}
                />
              </div>

              <div className="flex flex-col gap-1.5 min-w-0">
                <div className="rounded-lg bg-surface border border-borderline p-2 flex flex-col gap-0.5">
                  <span className="text-[9px] font-mono uppercase tracking-wider text-slate-400">
                    {receipt.next_champion.crowned ? 'New Champion' : 'Defending'}
                  </span>
                  <div className="flex items-center gap-1.5 min-w-0">
                    <CountryFlag
                      code={receipt.next_champion.code}
                      label={receipt.next_champion.name}
                      className="w-5 h-3.5 rounded-[2px]"
                    />
                    <span className="font-bold text-sm text-slate-100 truncate">
                      {receipt.next_champion.name}
                    </span>
                  </div>
                  <span className="font-mono text-[10px] text-champion-crown">
                    Streak {receipt.next_champion.reign_wins}W · Best {receipt.next_champion.best_reign}W
                  </span>
                </div>

                <div className="rounded-lg bg-surface border border-borderline px-2 py-1 flex items-center justify-between text-[11px]">
                  <span className="text-slate-400">Result</span>
                  <span className="font-mono font-semibold text-slate-200">
                    {formatTermination(receipt.termination)}
                  </span>
                </div>
              </div>
            </div>

            {/* Compact 3-Column Stat Row (fits horizontally on phone too) */}
            <div className="grid grid-cols-3 gap-1.5">
              <div className="rounded-lg bg-surface border border-borderline px-2 py-1.5 flex flex-col gap-0.5 min-w-0">
                <span className="text-[9px] font-mono text-slate-400">MVP</span>
                {receipt.mvp_country ? (
                  <div className="flex items-center gap-1 min-w-0">
                    <CountryFlag
                      code={receipt.mvp_country.code}
                      label={receipt.mvp_country.name}
                      className="w-3.5 h-2.5 rounded-[2px] shrink-0"
                    />
                    <span className="font-mono text-[11px] font-bold text-slate-100 truncate">
                      {receipt.mvp_country.share_pct}%
                    </span>
                  </div>
                ) : (
                  <span className="font-mono text-[11px] text-slate-400 truncate">
                    {isDraw ? 'None' : 'Bot'}
                  </span>
                )}
              </div>

              <div className="rounded-lg bg-surface border border-borderline px-2 py-1.5 flex flex-col gap-0.5 min-w-0">
                <span className="text-[9px] font-mono text-slate-400">Moves</span>
                <span className="font-mono text-[11px] font-bold text-slate-100">
                  {receipt.total_moves}
                </span>
              </div>

              <div className="rounded-lg bg-surface border border-borderline px-2 py-1.5 flex flex-col gap-0.5 min-w-0">
                <span className="text-[9px] font-mono text-slate-400">Sync</span>
                {syncVotesCast > 0 ? (
                  <span className="font-mono text-[11px] font-bold text-slate-100 truncate">
                    {syncRate}%
                  </span>
                ) : (
                  <span className="font-mono text-[11px] text-slate-400 truncate">–</span>
                )}
              </div>
            </div>

            {/* Footer with live game URL baked into the exported PNG */}
            <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-borderline/80 text-[10px] font-mono">
              <span className="text-slate-400">Play the next live game</span>
              <span className="text-slate-100 font-semibold truncate">{gameDisplayHost}</span>
            </div>
          </div>

          {feedback && (
            <div className="mt-2 rounded-lg bg-obsidian border border-champion/40 px-3 py-1 text-center text-xs font-mono text-champion inline-flex items-center justify-center gap-1.5 w-full">
              <Check className="w-3.5 h-3.5" />
              {feedback}
            </div>
          )}

          {/* Support prompt sits OUTSIDE cardRef so exported PNG receipts stay clean */}
          <div className="mt-2">
            <SupportStrip country={userCountry} />
          </div>
        </div>

        {/* Action Buttons */}
        <div className="px-3 sm:px-4 pb-3 pt-2 border-t border-borderline grid grid-cols-2 sm:flex sm:flex-wrap gap-2 shrink-0 bg-surface">
          {canNativeShare && (
            <button
              type="button"
              disabled={busyAction !== null}
              onClick={() => void handleNativeShare()}
              className="col-span-2 min-h-[44px] flex-1 inline-flex items-center justify-center gap-1.5 px-3 rounded-xl bg-champion text-slate-950 text-xs font-bold hover:brightness-110 active:scale-[0.99] transition"
            >
              <Share2 className="w-4 h-4" />
              {busyAction === 'share' ? 'Preparing…' : 'Share Card'}
            </button>
          )}

          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => void handleCopy()}
            className="min-h-[44px] flex-1 inline-flex items-center justify-center gap-1.5 px-3 rounded-xl bg-obsidian border border-borderline text-slate-100 text-xs font-semibold hover:border-slate-500 active:scale-[0.99] transition"
          >
            <Copy className="w-4 h-4" />
            {busyAction === 'copy' ? 'Copying…' : 'Copy PNG'}
          </button>

          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => void handleDownload()}
            className="min-h-[44px] flex-1 inline-flex items-center justify-center gap-1.5 px-3 rounded-xl bg-obsidian border border-borderline text-slate-100 text-xs font-semibold hover:border-slate-500 active:scale-[0.99] transition"
          >
            <Download className="w-4 h-4" />
            {busyAction === 'download' ? 'Saving…' : 'Save PNG'}
          </button>

          <a
            href={shareOnXUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="col-span-2 sm:col-span-1 min-h-[44px] flex-1 inline-flex items-center justify-center gap-1.5 px-3 rounded-xl bg-slate-100 text-slate-950 text-xs font-bold hover:bg-white active:scale-[0.99] transition"
          >
            <Share2 className="w-3.5 h-3.5" />
            Post on X
          </a>
        </div>
      </div>
    </div>
  );
}
