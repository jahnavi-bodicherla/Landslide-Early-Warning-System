import { Fragment } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { usePoll } from '../lib/platform'
import { ErrorNote, Figure, Loading, PageHead, Sheet } from '../components/primitives'

const AX = { stroke: '#7E9794', fontSize: 11 }
const PIPE = ['Data sources (simulated)', 'Data quality and anomaly engine', 'Feature processing',
  'Engine A: susceptibility + Engine B: trigger / nowcast', 'Risk fusion', 'Multi-signal confirmation', 'Risk state',
  'Explanation', 'Exposure and impact', 'Decision and response', 'Public warning, SOS, incident command', 'Response tracking', 'Resolution and replay']

export default function AIIntel() {
  const { data, error } = usePoll('/api/ai-intelligence', 0)
  if (error) return <ErrorNote message={error} />
  if (!data) return <Loading />
  const m = data.metrics
  const cm = data.confusion_matrix
  const ab = data.feature_ablation
  return (
    <div className="p-4 lg:p-5">
      <PageHead title="AI / model intelligence" note={data.role} />
      <div className="sheet mb-4 grid grid-cols-2 gap-4 p-4 sm:grid-cols-3 lg:grid-cols-6">
        <Figure label="Accuracy" value={`${(m.accuracy * 100).toFixed(1)}%`} />
        <Figure label="Precision" value={`${(m.precision * 100).toFixed(1)}%`} />
        <Figure label="Recall" value={`${(m.recall * 100).toFixed(1)}%`} />
        <Figure label="F1" value={`${(m.f1 * 100).toFixed(1)}%`} />
        <Figure label="ROC-AUC" value={m.roc_auc.toFixed(3)} />
        <Figure label="5-fold CV AUC" value={`${m.cv_roc_auc_mean.toFixed(3)} ± ${m.cv_roc_auc_std.toFixed(3)}`} />
        <p className="hint col-span-full">Measured on a held-out split of the synthetic prototype dataset ({data.n_train} train / {data.n_test} test, scikit-learn {data.sklearn_version}). Not field-validated.</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Sheet title="Model">
          <dl className="grid grid-cols-[130px_1fr] gap-y-1 text-[13px]">
            <dt className="text-soft">Algorithm</dt><dd>{data.model}</dd>
            <dt className="text-soft">Training data</dt><dd>Synthetic prototype dataset, {data.n_samples_total.toLocaleString()} rows, {(data.positive_rate * 100).toFixed(1)}% positive</dd>
            <dt className="text-soft">Features</dt><dd>{data.features.length} deployed environmental features</dd>
            <dt className="text-soft">Trained</dt><dd className="num">{data.trained_at?.slice(0, 19).replace('T', ' ')}</dd>
          </dl>
          <p className="mt-3 text-[13px]">{data.selection}</p>
        </Sheet>
        <Sheet title="Confusion matrix (held-out test set)">
          <table className="num w-full text-center text-[15px]">
            <thead><tr className="text-[12px] text-mute"><th /><th className="font-normal">Predicted no event</th><th className="font-normal">Predicted event</th></tr></thead>
            <tbody>
              <tr><th className="text-left text-[12px] font-normal text-mute">Actual no event</th><td className="border border-rule bg-stable/15 py-3">{cm.true_negative}<div className="text-[11px] text-mute">true negative</div></td><td className="border border-rule py-3">{cm.false_positive}<div className="text-[11px] text-mute">false alarm</div></td></tr>
              <tr><th className="text-left text-[12px] font-normal text-mute">Actual event</th><td className="border border-rule py-3">{cm.false_negative}<div className="text-[11px] text-mute">missed event</div></td><td className="border border-rule bg-stable/15 py-3">{cm.true_positive}<div className="text-[11px] text-mute">true positive</div></td></tr>
            </tbody>
          </table>
        </Sheet>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Sheet title="Feature importance">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={data.feature_importance} layout="vertical" margin={{ left: 10 }}>
              <CartesianGrid stroke="#28413F" horizontal={false} />
              <XAxis type="number" tick={AX} stroke="#34514E" tickFormatter={(v) => `${(v * 100).toFixed(0)}%`} />
              <YAxis type="category" dataKey="label" tick={AX} stroke="#34514E" width={140} />
              <Tooltip contentStyle={{ background: '#142628', border: '1px solid #34514E', fontSize: 12 }} formatter={(v) => `${(v * 100).toFixed(1)}%`} />
              <Bar dataKey="importance" fill="#86CBE0" />
            </BarChart>
          </ResponsiveContainer>
          <p className="hint">Mean decrease in impurity. Association, not causation.</p>
        </Sheet>
        <Sheet title="Model comparison" bodyClass="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead><tr className="text-left text-mute">{['Model', 'Accuracy', 'Recall', 'ROC-AUC'].map((h) => <th key={h} className="py-1 font-normal">{h}</th>)}</tr></thead>
            <tbody className="num">{data.model_comparison.map((r) => (
              <tr key={r.model} className="border-t border-rule"><td className="py-1.5 font-sans">{r.model}</td><td>{r.accuracy}</td><td>{r.recall}</td><td>{r.roc_auc}</td></tr>
            ))}</tbody>
          </table>
          {ab && (
            <div className="mt-4">
              <h3 className="font-cond text-[15px] font-semibold">Ablation: do the 30- and 90-day windows help?</h3>
              <table className="mt-1 w-full text-[13px]">
                <thead><tr className="text-left text-mute"><th className="py-1 font-normal">Feature set</th><th className="font-normal">Accuracy</th><th className="font-normal">Recall</th><th className="font-normal">ROC-AUC</th></tr></thead>
                <tbody className="num">{[['Without long windows', ab.without_long_windows], ['With long windows', ab.with_long_windows]].map(([l, r]) => (
                  <tr key={l} className="border-t border-rule"><td className="py-1.5 font-sans">{l}</td><td>{r.accuracy}</td><td>{r.recall}</td><td>{r.roc_auc}</td></tr>
                ))}</tbody>
              </table>
              <p className="mt-1 text-[12.5px] text-soft">{ab.conclusion}</p>
            </div>
          )}
        </Sheet>
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Sheet title="Where the model sits in the system">
          <ol className="space-y-1 text-[13px]">{PIPE.map((p, i) => (
            <li key={p} className={`border-l-2 pl-2 ${i === 3 ? 'border-rain font-medium' : 'border-rule2 text-soft'}`}>{p}</li>
          ))}</ol>
          <p className="hint mt-2">The Random Forest is one component of engine B. Every other step is a transparent prototype rule.</p>
        </Sheet>
        <Sheet title="Dataset and limitations">
          <dl className="grid grid-cols-[80px_1fr] gap-y-0.5 text-[13px]">{['name', 'kind', 'source'].filter((k) => data.dataset?.[k]).map((k) => (
            <Fragment key={k}><dt className="text-soft">{k[0].toUpperCase() + k.slice(1)}</dt><dd>{String(data.dataset[k])}</dd></Fragment>))}</dl>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-[13px]">{data.limitations.map((l) => <li key={l}>{l}</li>)}</ul>
          <p className="hint mt-2">{data.disclaimer}</p>
        </Sheet>
      </div>
      <Sheet title="Deployed features" className="mt-4" bodyClass="overflow-x-auto">
        <table className="w-full text-[13px]"><tbody>{data.features.map((f) => (
          <tr key={f.name} className="border-t border-rule"><td className="py-1.5">{f.label}</td><td className="text-soft">{f.unit}</td><td className="text-soft">{f.description}</td></tr>
        ))}</tbody></table>
      </Sheet>
    </div>
  )
}
