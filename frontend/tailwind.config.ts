import type { Config } from 'tailwindcss';
export default {
  content: ['./app/**/*.{js,ts,jsx,tsx}', './components/**/*.{js,ts,jsx,tsx}'],
  theme: { extend: {
    colors: { plum: '#49334E', ink: '#242033', mist: '#F7F6F9', edge: '#E6E3EB' },
    boxShadow: { soft: '0 16px 45px -28px rgba(48,29,57,.24)' }
  } }, plugins: []
} satisfies Config;
