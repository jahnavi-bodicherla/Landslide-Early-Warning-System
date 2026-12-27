// leaflet.markercluster attaches itself to a global `L`; set it before that import runs.
import L from 'leaflet'
window.L = L
export default L
