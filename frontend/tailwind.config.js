/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        night: '#0F1D1F',
        deck: '#142628',
        raise: '#1A3033',
        rule: '#28413F',
        rule2: '#34514E',
        ink: '#E7F0EE',
        soft: '#A9BDBA',
        mute: '#7E9794',
        rain: '#86CBE0',
        stable: '#35A266',
        watch: '#D8B42A',
        prepare: '#E8832B',
        evacuate: '#E2453B',
        emergency: '#FF3347',
        emergencybg: '#5C0A14',
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', 'system-ui', 'sans-serif'],
        cond: ['"IBM Plex Sans Condensed"', '"IBM Plex Sans"', 'system-ui', 'sans-serif'],
      },
      borderRadius: { DEFAULT: '3px', sm: '2px' },
    },
  },
  plugins: [],
}
