import { useCallback, useEffect, useRef, useState } from 'react';
import { Chessboard } from 'react-chessboard';
import { toBlob } from 'html-to-image';
import { Check, Copy, Crown, Download, Eye, Share2, Skull, Sparkles, Trophy, X } from 'lucide-react';
import type { MatchReceipt } from '../types';
import { formatTermination } from '../utils/evalFormat';
import { CountryFlag } from './CountryFlag';

interface MatchReceiptModalProps {
  receipt: MatchReceipt;
  remainingMs: number;
  cooldownDurationMs: number;
  syncRate: number;
  syncVotesCast: number;
}

export function MatchReceiptModal({
  receipt,
  remainingMs,
  cooldownDurationMs,
  syncRate,
  syncVotesCast,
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
        const probe = new File([''], 'worldboard.png', { type: 'image/png' });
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
    ? `DRAW BY ${formatTermination(receipt.termination).toUpperCase()} IN ${receipt.total_moves} MOVES`
    : receipt.next_champion.crowned
      ? `${receipt.next_champion.name.toUpperCase()} DETHRONED ${receipt.previous_champion.name.toUpperCase()} IN ${receipt.total_moves} MOVES`
      : `${receipt.next_champion.name.toUpperCase()} DEFENDS THE CROWN (${receipt.next_champion.reign_wins}W STREAK)`;

  const tweetText = (() => {
    const lines = [
      `WorldBoard #${receipt.game_id}: ${
        isDraw
          ? `Draw (${formatTermination(receipt.termination)}) in ${receipt.total_moves} moves`
          : receipt.next_champion.crowned
            ? `${receipt.next_champion.name} dethroned ${receipt.previous_champion.name} in ${receipt.total_moves} moves!`
            : `${receipt.next_champion.name} defended the crown (${receipt.next_champion.reign_wins}W streak) in ${receipt.total_moves} moves!`
      }`,
    ];
    if (receipt.mvp_country) {
      lines.push(`MVP: ${receipt.mvp_country.name} (${receipt.mvp_country.share_pct}% winning votes)`);
    }
    if (receipt.biggest_blunder) {
      lines.push(
        `Biggest Blunder: Move ${receipt.biggest_blunder.move_number} ${receipt.biggest_blunder.san} (${receipt.biggest_blunder.votes} votes)`,
      );
    }
    if (syncVotesCast > 0) {
      lines.push(`My Hive-Mind Sync: ${syncRate}% (${syncVotesCast} votes)`);
    }
    lines.push(typeof window !== 'undefined' ? window.location.origin : '');
    return lines.filter(Boolean).join('\n');
  })();

  const shareOnXUrl = `https://twitter.com/intent/tweet?text=${encodeURIComponent(tweetText)}`;

  const handleDownload = async () => {
    setBusyAction('download');
    try {
      const blob = await renderCardBlob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `worldboard-${receipt.game_id.toLowerCase()}.png`;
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
      const file = new File([blob], `worldboard-${receipt.game_id.toLowerCase()}.png`, {
        type: 'image/png',
      });
      await navigator.share({
        title: `WorldBoard #${receipt.game_id}`,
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

        {/* Scrollable Exportable Receipt Card */}
        <div className="p-3 sm:p-4 overflow-y-auto">
          <div
            ref={cardRef}
            className="rounded-xl border border-borderline bg-obsidian p-4 flex flex-col gap-3"
          >
            {/* Card Header */}
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <Crown className="w-4 h-4 text-champion-crown" />
                <span className="font-mono text-[11px] font-bold tracking-widest text-slate-300 uppercase">
                  WORLDBOARD • MATCH #{receipt.game_id}
                </span>
              </div>
              {isNewRecord && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-champion-crown/20 border border-champion-crown/60 text-[10px] font-mono font-bold text-champion-crown">
                  <Sparkles className="w-3 h-3" />
                  RECORD REIGN
                </span>
              )}
            </div>

            {/* Headline */}
            <h2 className="text-lg sm:text-xl font-bold tracking-tight leading-snug text-slate-50">
              {headline}
            </h2>

            {/* Final Mini-Board + Champion Badge */}
            <div className="grid grid-cols-[120px_1fr] sm:grid-cols-[148px_1fr] gap-3 items-center">
              <div className="w-[120px] sm:w-[148px] aspect-square rounded-lg overflow-hidden border border-borderline pointer-events-none">
                <Chessboard
                  id={`receipt-board-${receipt.game_id}`}
                  position={receipt.final_fen}
                  arePiecesDraggable={false}
                  customDarkSquareStyle={{ backgroundColor: '#1E293B' }}
                  customLightSquareStyle={{ backgroundColor: '#334155' }}
                  animationDuration={0}
                />
              </div>

              <div className="flex flex-col gap-2 min-w-0">
                <div className="rounded-lg bg-surface border border-borderline p-2.5 flex flex-col gap-1">
                  <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                    {receipt.next_champion.crowned ? 'New Champion' : 'Defending Champion'}
                  </span>
                  <div className="flex items-center gap-2 min-w-0">
                    <CountryFlag
                      code={receipt.next_champion.code}
                      label={receipt.next_champion.name}
                      className="w-6 h-4 rounded-[2px]"
                    />
                    <span className="font-bold text-sm sm:text-base text-slate-100 truncate">
                      {receipt.next_champion.name}
                    </span>
                  </div>
                  <span className="font-mono text-[11px] text-champion-crown">
                    Streak: {receipt.next_champion.reign_wins}W · Best: {receipt.next_champion.best_reign}W
                  </span>
                </div>

                <div className="rounded-lg bg-surface border border-borderline px-2.5 py-1.5 flex items-center justify-between text-xs">
                  <span className="text-slate-400">Result</span>
                  <span className="font-mono font-semibold text-slate-200">
                    {formatTermination(receipt.termination)}
                  </span>
                </div>
              </div>
            </div>

            {/* 3 Viral Stat Tiles */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
              <div className="rounded-lg bg-surface border border-borderline p-2.5 flex flex-col gap-1">
                <span className="text-[10px] font-mono uppercase text-slate-400">MVP Country</span>
                {receipt.mvp_country ? (
                  <div className="flex items-center gap-1.5 min-w-0">
                    <CountryFlag
                      code={receipt.mvp_country.code}
                      label={receipt.mvp_country.name}
                      className="w-4 h-3 rounded-[2px]"
                    />
                    <span className="font-semibold text-xs text-slate-100 truncate">
                      {receipt.mvp_country.name}
                    </span>
                    <span className="font-mono text-[11px] text-champion ml-auto shrink-0">
                      {receipt.mvp_country.share_pct}%
                    </span>
                  </div>
                ) : (
                  <span className="font-mono text-xs text-slate-400">
                    {isDraw ? 'Draw — None' : 'Auto-Pilot'}
                  </span>
                )}
              </div>

              <div className="rounded-lg bg-surface border border-borderline p-2.5 flex flex-col gap-1">
                <span className="text-[10px] font-mono uppercase text-slate-400 inline-flex items-center gap-1">
                  <Skull className="w-3 h-3 text-urgent" />
                  Biggest Blunder
                </span>
                {receipt.biggest_blunder ? (
                  <div className="flex items-center justify-between gap-1 min-w-0">
                    <span className="font-mono text-xs font-bold text-red-200 truncate">
                      M{receipt.biggest_blunder.move_number} {receipt.biggest_blunder.san}
                    </span>
                    <span className="font-mono text-[10px] text-slate-400 shrink-0">
                      {receipt.biggest_blunder.votes}v
                    </span>
                  </div>
                ) : (
                  <span className="font-mono text-xs text-emerald-400">Clean game</span>
                )}
              </div>

              <div className="rounded-lg bg-surface border border-borderline p-2.5 flex flex-col gap-1">
                <span className="text-[10px] font-mono uppercase text-slate-400">Your Sync</span>
                {syncVotesCast > 0 ? (
                  <span className="font-mono text-xs font-bold text-slate-100">
                    {syncRate}%{' '}
                    <span className="font-normal text-slate-400">({syncVotesCast} votes)</span>
                  </span>
                ) : (
                  <span className="font-mono text-xs text-slate-400">Spectated</span>
                )}
              </div>
            </div>

            <div className="flex items-center justify-between text-[10px] font-mono text-slate-500 pt-0.5">
              <span>KING OF THE HILL • COUNTRY VS. THE WORLD</span>
              <span>worldboard</span>
            </div>
          </div>

          {feedback && (
            <div className="mt-2.5 rounded-lg bg-obsidian border border-champion/40 px-3 py-1.5 text-center text-xs font-mono text-champion inline-flex items-center justify-center gap-1.5 w-full">
              <Check className="w-3.5 h-3.5" />
              {feedback}
            </div>
          )}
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
