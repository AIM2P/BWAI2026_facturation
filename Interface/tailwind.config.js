/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f3f6fb',
          100: '#e6ecf6',
          200: '#c7d4e8',
          300: '#9db3d4',
          400: '#6d8cba',
          500: '#4a6ba3',
          600: '#38548a',
          700: '#2e4370',
          800: '#233355',
          900: '#1b2740',
          950: '#111a2c',
        },
        teal: {
          50: '#effaf9',
          100: '#d7f1f0',
          200: '#b0e2e2',
          300: '#7ccacb',
          400: '#46abae',
          500: '#2b8f93',
          600: '#227479',
          700: '#1e5d62',
          800: '#1c4c4f',
          900: '#1b4042',
        },
        // semantic
        success: {
          50: '#effaf4',
          100: '#d7f2e4',
          500: '#1e9e5a',
          600: '#16854a',
          700: '#13683b',
        },
        warning: {
          50: '#fdf7ec',
          100: '#f9ecd2',
          500: '#c78a1c',
          600: '#a87215',
          700: '#895c12',
        },
        danger: {
          50: '#fdf1f1',
          100: '#fadcdc',
          500: '#d24a4a',
          600: '#b93c3c',
          700: '#983131',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Plus Jakarta Sans', 'Inter', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 2px rgba(17, 26, 44, 0.05), 0 1px 3px rgba(17, 26, 44, 0.06)',
        raised: '0 4px 12px rgba(17, 26, 44, 0.08), 0 2px 4px rgba(17, 26, 44, 0.05)',
        modal: '0 20px 50px rgba(17, 26, 44, 0.25)',
      },
    },
  },
  plugins: [],
};
