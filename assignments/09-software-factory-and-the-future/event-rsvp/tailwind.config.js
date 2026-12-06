/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        display: ['Fraunces', 'Georgia', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      colors: {
        ink: {
          50: '#f7f6f3',
          100: '#efede8',
          200: '#dcd8ce',
          300: '#c0b9a9',
          400: '#948a76',
          500: '#6f6656',
          600: '#57503f',
          700: '#403b2f',
          800: '#2b2820',
          900: '#1a1813',
        },
        moss: {
          50: '#f2f7f0',
          100: '#e0ecdd',
          200: '#c2d9bd',
          300: '#97bc92',
          400: '#6c9c69',
          500: '#4d7f4c',
          600: '#3a653b',
          700: '#2f5030',
          800: '#274029',
          900: '#1f3422',
        },
        clay: {
          50: '#faf5ef',
          100: '#f3e8d9',
          200: '#e6ceae',
          300: '#d5ac7c',
          400: '#c78f54',
          500: '#b87a3f',
          600: '#9c6032',
          700: '#7d4a2b',
          800: '#663d28',
          900: '#553322',
        },
      },
      boxShadow: {
        card: '0 1px 2px rgba(26, 24, 19, 0.06), 0 4px 12px rgba(26, 24, 19, 0.06)',
        'card-hover':
          '0 2px 4px rgba(26, 24, 19, 0.08), 0 12px 28px rgba(26, 24, 19, 0.12)',
      },
    },
  },
  plugins: [],
};
