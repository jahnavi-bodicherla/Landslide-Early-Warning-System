import { PageHead, Sheet } from '../components/primitives'

const FLOW = ['Monitor', 'Detect', 'Validate sensor data', 'Cross-check signals', 'Understand the trajectory', 'Confirm escalation', 'Explain why',
  'Estimate downstream impact', 'Update the risk zone', 'Warn affected people', 'Generate SOS', 'Let people request help', 'Call or message authority',
  'Attach location', 'Authority acknowledges', 'Dispatch response', 'Track response', 'Resolve', 'Replay and analyse']

export default function About() {
  return (
    <div className="max-w-5xl p-4 lg:p-5">
      <PageHead title="About the prototype" note="Adaptive Landslide Intelligence & Early Response System, by team Idea2Forge, Smart India Hackathon 2026." />
      <div className="space-y-4">
        <Sheet title="What it is">
          <p className="max-w-3xl text-[15px]">An adaptive landslide intelligence and two-way early-response platform for the North Eastern Region. It evaluates slope conditions continuously, confirms whether risk is genuinely escalating, explains why, identifies the affected area, issues a simulated geo-targeted warning, lets people request help, and manages the response to resolution.</p>
          <ol className="mt-3 flex flex-wrap gap-1.5">{FLOW.map((f, i) => <li key={f} className="tag"><span className="num text-mute">{i + 1}</span>{f}</li>)}</ol>
        </Sheet>
        <div className="grid gap-4 md:grid-cols-2">
          <Sheet title="How a risk state is decided">
            <ol className="list-decimal space-y-1.5 pl-5 text-[13.5px]">
              <li>Engine A scores how naturally vulnerable the slope is from terrain, geology, land cover and history.</li>
              <li>Engine B checks current conditions: the Random Forest scores rainfall and wetness; transparent rules read simulated ground movement against the zone's own thresholds.</li>
              <li>The fusion engine combines both into an internal score.</li>
              <li>The confirmation engine caps the state by independent evidence: one group gives WATCH, two give PREPARE, all three give EVACUATE, and all three with sustained acceleration give EMERGENCY.</li>
              <li>The anomaly engine removes readings that related sensors do not support, before confirmation.</li>
            </ol>
          </Sheet>
          <Sheet title="What is simulated">
            <ul className="list-disc space-y-1.5 pl-5 text-[13.5px]">
              <li>All 160 monitoring zones are prototype locations, not deployed sensor sites.</li>
              <li>Every sensor reading, including deformation, comes from a simulation.</li>
              <li>Public warnings, SOS delivery, calls, messages and acknowledgements are simulated. Nothing is sent to any phone, police station or disaster-management authority.</li>
              <li>Location attached to a request is the monitoring zone's prototype coordinates. No phone is tracked.</li>
              <li>Population, road and infrastructure figures are prototype vulnerability estimates.</li>
              <li>Thresholds are prototype site profiles, not operational government thresholds. Escalation windows are trend estimates, never guarantees.</li>
            </ul>
          </Sheet>
        </div>
        <Sheet title="What a real deployment would need">
          <ul className="list-disc space-y-1.5 pl-5 text-[13.5px]">
            <li>A model trained and validated on a real landslide inventory, with spatial and temporal hold-out and calibrated uncertainty.</li>
            <li>Instrumented slopes (rain gauges, soil moisture probes, extensometers, tiltmeters) and a gateway feeding the ingestion service.</li>
            <li>Thresholds set with geotechnical and disaster-management authorities.</li>
            <li>Authorised warning channels, integrated only through the communication service, with the competent authority deciding what is sent.</li>
          </ul>
        </Sheet>
      </div>
    </div>
  )
}
