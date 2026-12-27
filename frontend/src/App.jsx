import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Shell from './components/Shell'
import { Loading } from './components/primitives'
import CommandCentre from './pages/CommandCentre'

const RiskIntelligence = lazy(() => import('./pages/RiskIntelligence'))
const Monitoring = lazy(() => import('./pages/Monitoring'))
const Incidents = lazy(() => import('./pages/Incidents'))
const Alerts = lazy(() => import('./pages/Alerts'))
const PublicWarnings = lazy(() => import('./pages/PublicWarnings'))
const ResponseOps = lazy(() => import('./pages/ResponseOps'))
const ScenarioLab = lazy(() => import('./pages/ScenarioLab'))
const RegionalIntel = lazy(() => import('./pages/RegionalIntel'))
const AIIntel = lazy(() => import('./pages/AIIntel'))
const DataHealth = lazy(() => import('./pages/DataHealth'))
const Location = lazy(() => import('./pages/Location'))
const Demo = lazy(() => import('./pages/Demo'))
const About = lazy(() => import('./pages/About'))

// Old routes from the previous prototype redirect to their replacements.
const LEGACY = { '/dashboard': '/command-centre', '/live': '/monitoring', '/map': '/risk-intelligence', '/risk-map': '/risk-intelligence',
  '/sos': '/incidents', '/analytics': '/regional-intelligence', '/model': '/ai-intelligence', '/model-insights': '/ai-intelligence',
  '/presentation': '/demo' }

export default function App() {
  return (
    <Suspense fallback={<Loading />}>
      <Routes>
        <Route element={<Shell />}>
          <Route index element={<Navigate to="/command-centre" replace />} />
          <Route path="/command-centre" element={<CommandCentre />} />
          <Route path="/risk-intelligence" element={<RiskIntelligence />} />
          <Route path="/monitoring" element={<Monitoring />} />
          <Route path="/incidents" element={<Incidents />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/public-warnings" element={<PublicWarnings />} />
          <Route path="/response-operations" element={<ResponseOps />} />
          <Route path="/scenario-lab" element={<ScenarioLab />} />
          <Route path="/regional-intelligence" element={<RegionalIntel />} />
          <Route path="/ai-intelligence" element={<AIIntel />} />
          <Route path="/data-health" element={<DataHealth />} />
          <Route path="/location/:id" element={<Location />} />
          <Route path="/locations/:id" element={<Location />} />
          <Route path="/demo" element={<Demo />} />
          <Route path="/about" element={<About />} />
          {Object.entries(LEGACY).map(([from, to]) => <Route key={from} path={from} element={<Navigate to={to} replace />} />)}
          <Route path="*" element={<Navigate to="/command-centre" replace />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
