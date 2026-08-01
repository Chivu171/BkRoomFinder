import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#003366',
          deep: '#001F45',
          mid: '#0B3D7A',
        },
        ink: '#10213B',
        steel: {
          DEFAULT: '#42536E',
          light: '#64758F',
          bright: '#A7B7CC',
        },
        blueprint: {
          DEFAULT: '#EEF3FA',
          deep: '#DFE8F4',
        },
        surface: '#FFFFFF',
        line: {
          DEFAULT: '#D9E2EE',
          dark: '#C3CFDF',
        },
        gold: {
          DEFAULT: '#F5B50A',
          bright: '#FFC72C',
          soft: '#FBF3D9',
        },
        danger: {
          DEFAULT: '#C8372D',
          soft: '#FBEAE8',
        },
      },
      fontFamily: {
        sans: ['var(--font-inter)', 'system-ui', 'sans-serif'],
        display: ['var(--font-space-grotesk)', 'var(--font-inter)', 'sans-serif'],
      },
      letterSpacing: {
        tightest: '-0.04em',
        tighter: '-0.02em',
      },
      boxShadow: {
        card: '0 1px 2px rgba(0, 31, 69, 0.04), 0 10px 30px -12px rgba(0, 31, 69, 0.16)',
        lift: '0 2px 4px rgba(0, 31, 69, 0.06), 0 18px 44px -14px rgba(0, 31, 69, 0.22)',
        ring: '0 0 0 2px #F5B50A',
      },
      keyframes: {
        'rise-in': {
          '0%': { opacity: '0', transform: 'translateY(10px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
        'draw-ring': {
          '0%': { strokeDashoffset: '1' },
          '100%': { strokeDashoffset: '0' },
        },
        'pop-in': {
          '0%': { opacity: '0', transform: 'scale(0.96)' },
          '100%': { opacity: '1', transform: 'scale(1)' },
        },
      },
      animation: {
        'rise-in': 'rise-in 0.4s cubic-bezier(0.16, 1, 0.3, 1) both',
        'pop-in': 'pop-in 0.2s cubic-bezier(0.16, 1, 0.3, 1) both',
        'draw-ring': 'draw-ring 0.9s cubic-bezier(0.16, 1, 0.3, 1) forwards',
      },
    },
  },
  plugins: [],
};

export default config;
