import { useState } from 'react';
import { QRCodeSVG } from 'qrcode.react';
import { Check, Coffee, Copy, ExternalLink, Smartphone } from 'lucide-react';

const DEFAULT_BMC_URL = 'https://buymeacoffee.com/demochessy';

interface SupportStripProps {
  country: string | null;
  compact?: boolean;
}

export function SupportStrip({ country, compact = false }: SupportStripProps) {
  const bmcUrl = import.meta.env.VITE_BMC_URL?.trim() || DEFAULT_BMC_URL;
  const upiId = import.meta.env.VITE_UPI_ID?.trim() || '';
  const hasUpi = upiId.length > 0;
  const isIndia = (country ?? '').toUpperCase() === 'IN';

  const [showAlternate, setShowAlternate] = useState(false);
  const [copied, setCopied] = useState(false);

  const primaryIsUpi = hasUpi && isIndia;
  const showingUpi = hasUpi && (primaryIsUpi ? !showAlternate : showAlternate);
  const upiUri = `upi://pay?pa=${encodeURIComponent(upiId)}&pn=${encodeURIComponent('Demochessy')}&cu=INR`;

  const handleCopyUpi = async () => {
    try {
      await navigator.clipboard.writeText(upiId);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  if (compact) {
    return (
      <div className="flex flex-wrap items-center justify-center gap-x-3 gap-y-1 text-[11px] text-slate-500">
        {showingUpi ? (
          <>
            <button
              type="button"
              onClick={() => void handleCopyUpi()}
              className="inline-flex items-center gap-1 text-slate-400 hover:text-slate-200 font-mono"
            >
              {copied ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
              {copied ? 'UPI copied' : 'Support via UPI'}
            </button>
            <button
              type="button"
              onClick={() => setShowAlternate((v) => !v)}
              className="text-slate-600 hover:text-slate-400 underline underline-offset-2"
            >
              Other ways
            </button>
          </>
        ) : (
          <>
            <a
              href={bmcUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-slate-400 hover:text-slate-200"
            >
              <Coffee className="w-3 h-3 text-amber-400" />
              Support the game
            </a>
            {hasUpi && (
              <button
                type="button"
                onClick={() => setShowAlternate((v) => !v)}
                className="text-slate-600 hover:text-slate-400 underline underline-offset-2"
              >
                Other ways
              </button>
            )}
          </>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-borderline bg-obsidian/70 p-3 flex flex-col gap-2.5">
      <div className="flex items-center justify-between gap-2 text-xs">
        <span className="text-slate-300 font-medium">
          Support the game
        </span>
        {hasUpi && (
          <button
            type="button"
            onClick={() => setShowAlternate((v) => !v)}
            className="text-[11px] text-slate-500 hover:text-slate-300 underline underline-offset-2"
          >
            Other ways to support
          </button>
        )}
      </div>

      {showingUpi ? (
        <div className="flex flex-col sm:flex-row items-center gap-3">
          {/* Desktop scannable QR code (local inline SVG, no external API) */}
          <div className="hidden sm:flex p-2 bg-white rounded-lg shrink-0">
            <QRCodeSVG value={upiUri} size={88} level="M" />
          </div>

          <div className="flex flex-col gap-2 w-full min-w-0">
            <span className="text-[11px] text-slate-400 leading-snug">
              Optional tip via UPI to help cover hosting &amp; dev costs.
            </span>
            <div className="flex items-center gap-2 flex-wrap">
              <a
                href={upiUri}
                className="sm:hidden min-h-[44px] flex-1 inline-flex items-center justify-center gap-1.5 px-3 rounded-lg bg-slate-100 text-slate-950 text-xs font-bold"
              >
                <Smartphone className="w-3.5 h-3.5" />
                Open UPI App
              </a>
              <button
                type="button"
                onClick={() => void handleCopyUpi()}
                className="min-h-[44px] flex-1 inline-flex items-center justify-center gap-1.5 px-3 rounded-lg bg-surface border border-borderline hover:border-slate-500 text-slate-100 text-xs font-mono"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? 'Copied!' : 'Copy UPI ID'}
              </button>
            </div>
            <span className="font-mono text-[10px] text-slate-500 truncate">{upiId}</span>
          </div>
        </div>
      ) : (
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
          <span className="text-[11px] text-slate-400 leading-snug">
            Voluntary tip to help keep the servers running.
          </span>
          <a
            href={bmcUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="min-h-[44px] inline-flex items-center justify-center gap-1.5 px-4 rounded-lg bg-amber-400 hover:bg-amber-300 text-slate-950 text-xs font-bold shrink-0 transition"
          >
            <Coffee className="w-4 h-4" />
            Buy me a coffee
            <ExternalLink className="w-3 h-3" />
          </a>
        </div>
      )}
    </div>
  );
}
