export function formatGameLabel(gameId: string): string {
  const match = gameId.match(/(\d+)$/);
  if (!match) return gameId;
  return `Game ${Number(match[1])}`;
}

export function formatEvalScore(score: number): string {
  if (score >= 50) return '+M';
  if (score <= -50) return '-M';
  const rounded = score.toFixed(1);
  return score > 0 ? `+${rounded}` : rounded;
}

export function formatBlunderDelta(evalDelta: number, evalAfter: number): string {
  if (evalAfter <= -50 && evalDelta <= -50) return 'Blundered Mate';
  if (evalAfter >= 50 && evalDelta <= -50) return 'Blundered Mate';
  if (evalDelta <= -50) return '→ Mate';
  return `${evalDelta.toFixed(1)}`;
}

/** Map White-perspective eval score into 0..100 percentage height/width for Champion (White). */
export function evalToWhitePct(score: number): number {
  if (score >= 50) return 100;
  if (score <= -50) return 0;
  const clamped = Math.max(-12, Math.min(12, score));
  // Smooth tanh curve so small advantages feel visible and big edges saturate cleanly.
  const normalized = Math.tanh(clamped / 4.2);
  return 50 + normalized * 48;
}

export function formatTermination(term: string): string {
  switch (term) {
    case 'CHECKMATE':
      return 'Checkmate';
    case 'STALEMATE':
      return 'Stalemate';
    case 'INSUFFICIENT_MATERIAL':
      return 'Insufficient Material';
    case 'THREEFOLD_REPETITION':
      return 'Threefold Repetition';
    case 'FIFTY_MOVE_RULE':
      return '50-Move Rule';
    case 'MAX_PLIES':
      return 'Max Moves Reached';
    default:
      return term;
  }
}
