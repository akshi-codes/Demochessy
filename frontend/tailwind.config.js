/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      screens: {
        xs: '400px',
      },
      colors: {
        obsidian: '#0B0E14',
        surface: '#131823',
        borderline: '#1F2737',
        champion: {
          DEFAULT: '#F8FAFC',
          crown: '#CBD5E1',
        },
        world: {
          DEFAULT: '#94A3B8',
        },
        urgent: '#EF4444',
      },
      fontFamily: {
        display: ['"Bricolage Grotesque"', 'Inter', 'system-ui', 'sans-serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      keyframes: {
        'pulse-urgent': {
          '0%, 100%': { opacity: '1' },
          '50%': { opacity: '0.45' },
        },
      },
      animation: {
        'pulse-urgent': 'pulse-urgent 0.7s ease-in-out infinite',
      },
    },
  },
  plugins: [],
};
