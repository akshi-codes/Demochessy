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

export function isKnightMove(fromSq: string, toSq: string): boolean {
  const df = Math.abs(fromSq.charCodeAt(0) - toSq.charCodeAt(0));
  const dr = Math.abs(Number(fromSq[1]) - Number(toSq[1]));
  return (df === 1 && dr === 2) || (df === 2 && dr === 1);
}

/**
 * Compute start, optional L-bend elbow (for knight jumps), base of arrowhead, and tip angle.
 * Longer axis goes first (classic chess L-arrow convention).
 */
export function buildArrowGeometry(
  fromSq: string,
  toSq: string,
  flipped: boolean,
  startPad: number,
  endPad: number,
): {
  fromCenter: Point;
  start: Point;
  elbow: Point | null;
  end: Point;
  tip: Point;
  angleRad: number;
} {
  const fromCenter = squareToCenter(fromSq, flipped);
  const toCenter = squareToCenter(toSq, flipped);

  if (isKnightMove(fromSq, toSq)) {
    const df = Math.abs(fromSq.charCodeAt(0) - toSq.charCodeAt(0));
    // Longer leg first: horizontal-then-vertical when df===2, else vertical-then-horizontal.
    const elbow: Point =
      df === 2
        ? { x: toCenter.x, y: fromCenter.y }
        : { x: fromCenter.x, y: toCenter.y };

    const leg1Dx = elbow.x - fromCenter.x;
    const leg1Dy = elbow.y - fromCenter.y;
    const leg1Dist = Math.hypot(leg1Dx, leg1Dy) || 1;
    const start: Point = {
      x: fromCenter.x + (leg1Dx / leg1Dist) * startPad,
      y: fromCenter.y + (leg1Dy / leg1Dist) * startPad,
    };

    const leg2Dx = toCenter.x - elbow.x;
    const leg2Dy = toCenter.y - elbow.y;
    const leg2Dist = Math.hypot(leg2Dx, leg2Dy) || 1;
    const ux2 = leg2Dx / leg2Dist;
    const uy2 = leg2Dy / leg2Dist;
    const end: Point = {
      x: toCenter.x - ux2 * endPad,
      y: toCenter.y - uy2 * endPad,
    };
    const tip: Point = {
      x: toCenter.x - ux2 * 8,
      y: toCenter.y - uy2 * 8,
    };
    return {
      fromCenter,
      start,
      elbow,
      end,
      tip,
      angleRad: Math.atan2(leg2Dy, leg2Dx),
    };
  }

  const dx = toCenter.x - fromCenter.x;
  const dy = toCenter.y - fromCenter.y;
  const dist = Math.hypot(dx, dy) || 1;
  const ux = dx / dist;
  const uy = dy / dist;
  return {
    fromCenter,
    start: { x: fromCenter.x + ux * startPad, y: fromCenter.y + uy * startPad },
    elbow: null,
    end: { x: toCenter.x - ux * endPad, y: toCenter.y - uy * endPad },
    tip: { x: toCenter.x - ux * 8, y: toCenter.y - uy * 8 },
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
