export const BOARD_SVG_SIZE = 800;
const SQUARE_SIZE = BOARD_SVG_SIZE / 8;

export interface Point {
  x: number;
  y: number;
}

export function squareToCenter(square: string, flipped: boolean): Point {
  const fileChar = square.charCodeAt(0) - 97; // a=0 .. h=7
  const rankNum = Number(square[1]) - 1; // 1=0 .. 8=7
  const col = flipped ? 7 - fileChar : fileChar;
  const row = flipped ? rankNum : 7 - rankNum;
  return {
    x: col * SQUARE_SIZE + SQUARE_SIZE / 2,
    y: row * SQUARE_SIZE + SQUARE_SIZE / 2,
  };
}

export function shortenArrow(
  from: Point,
  to: Point,
  startPad: number,
  endPad: number,
): { start: Point; end: Point; angleRad: number } {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const dist = Math.hypot(dx, dy) || 1;
  const ux = dx / dist;
  const uy = dy / dist;
  return {
    start: { x: from.x + ux * startPad, y: from.y + uy * startPad },
    end: { x: to.x - ux * endPad, y: to.y - uy * endPad },
    angleRad: Math.atan2(dy, dx),
  };
}

export function arrowStrokeWidth(pct: number): number {
  const clamped = Math.max(0, Math.min(100, pct));
  return 6 + (clamped / 100) * 16; // 6px..22px
}

export function arrowOpacity(pct: number): number {
  const clamped = Math.max(0, Math.min(100, pct));
  return 0.25 + (clamped / 100) * 0.65; // 0.25..0.90
}
