// Severity is always carried by a word as well as a colour.
export const STATES = ['STABLE', 'WATCH', 'PREPARE', 'EVACUATE', 'EMERGENCY']
export const RANK = Object.fromEntries(STATES.map((s, i) => [s, i]))

export const STATE_STYLE = {
  STABLE:    { hex: '#35A266', text: 'text-stable',    border: 'border-stable',    bg: 'bg-stable',    soft: 'bg-stable/10',    ink: '#0F1D1F' },
  WATCH:     { hex: '#D8B42A', text: 'text-watch',     border: 'border-watch',     bg: 'bg-watch',     soft: 'bg-watch/10',     ink: '#0F1D1F' },
  PREPARE:   { hex: '#E8832B', text: 'text-prepare',   border: 'border-prepare',   bg: 'bg-prepare',   soft: 'bg-prepare/10',   ink: '#0F1D1F' },
  EVACUATE:  { hex: '#E2453B', text: 'text-evacuate',  border: 'border-evacuate',  bg: 'bg-evacuate',  soft: 'bg-evacuate/10',  ink: '#FFFFFF' },
  EMERGENCY: { hex: '#FF3347', text: 'text-emergency', border: 'border-emergency', bg: 'bg-emergency', soft: 'bg-emergencybg', ink: '#FFFFFF' },
}

export const SUSCEPTIBILITY_HEX = { LOW: '#4E8F74', MODERATE: '#B8A548', HIGH: '#D0793A', 'VERY HIGH': '#C8463E' }
export const style = (s) => STATE_STYLE[s] || STATE_STYLE.STABLE

export const worst = (states) => states.reduce((w, s) => (RANK[s] > RANK[w] ? s : w), 'STABLE')
