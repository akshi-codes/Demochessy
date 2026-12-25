import type { CustomPieces } from 'react-chessboard/dist/chessboard/types';

/**
 * Override the solid-black pawn SVG with crisp white collar/head-cut lines
 * so black pawns read cleanly alongside the other black pieces on dark squares.
 */
export const CUSTOM_CHESS_PIECES: CustomPieces = {
  bP: ({ squareWidth }) => (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 45 45"
      width={squareWidth}
      height={squareWidth}
      style={{ display: 'block' }}
    >
      <path
        d="m 22.5,9 c -2.21,0 -4,1.79 -4,4 0,0.89 0.29,1.71 0.78,2.38 C 17.33,16.5 16,18.59 16,21 c 0,2.03 0.94,3.84 2.41,5.03 C 15.41,27.09 11,31.58 11,39.5 H 34 C 34,31.58 29.59,27.09 26.59,26.03 28.06,24.84 29,23.03 29,21 29,18.59 27.67,16.5 25.72,15.38 26.21,14.71 26.5,13.89 26.5,13 c 0,-2.21 -1.79,-4 -4,-4 z"
        fill="#0F172A"
        stroke="#0F172A"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
      {/* Crisp white collar, head-cut, and base lines for instant contrast */}
      <path
        d="M 19.3,15.5 C 21,16.6 24,16.6 25.7,15.5"
        fill="none"
        stroke="#F1F5F9"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
      <path
        d="M 18.2,26 C 20.4,27.4 24.6,27.4 26.8,26"
        fill="none"
        stroke="#F1F5F9"
        strokeWidth="1.4"
        strokeLinecap="round"
      />
      <path
        d="M 12.6,37.2 C 18.2,35.8 26.8,35.8 32.4,37.2"
        fill="none"
        stroke="#CBD5E1"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
    </svg>
  ),
};
