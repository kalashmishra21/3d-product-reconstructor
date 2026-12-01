import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Arrow } from '../components/Icons'
import { getTriposrReadiness } from '../lib/triposr.js'
import { metrics, researchStatus, trainedCategories } from '../model/modelFacts.js'
import { StageProgression } from '../model/StageSelector.jsx'
import { ModelPipeline } from '../model/ModelPipeline.jsx'
import { MetricExplanation } from '../model/MetricExplanation.jsx'

export default function Model() {
  const [serviceState, setServiceState] = useState('checking')
  const refreshServiceState = useCallback(async () => {
    setServiceState('checking')
    const result = await getTriposrReadiness()
    setServiceState(result.ready ? 'ready' : 'unavailable')
  }, [])

  useEffect(() => { void refreshServiceState() }, [refreshServiceState])

  return <section className="workspace-page" aria-labelledby="model-page-title">
    <div className="workspace-page-heading">
      <div>
        <p className="dash-kicker">MODEL EXPLORER</p>
        <h1 id="model-page-title">Pixel3Mesh<span className="text-olive">.</span></h1>
        <p>Explore the project's CNN-based research architecture and its reconstruction workflow.</p>
      </div>
      <span className="workspace-tag">RESEARCH ARCHITECTURE</span>
    </div>

    <div className="model-explorer">
      <div className="model-explorer-heading">
        <div><p className="dash-kicker">IMAGE TO GEOMETRY</p><h2>Three stages of graph deformation.</h2></div>
        <span>RESEARCH VISUALIZATION · NOT LIVE PREDICTED GEOMETRY</span>
      </div>
      <StageProgression />
      <ModelPipeline />
      <p className="model-context">{researchStatus}</p>
    </div>

    <section className="model-categories" aria-labelledby="research-categories-title">
      <div><p className="dash-kicker">PRODUCT EXPLORATION</p><h2 id="research-categories-title">E-commerce Focus Categories</h2></div>
      <ul>{trainedCategories.map(({ id, label }) => <li key={id}>{label}</li>)}</ul>
      <p className="model-context">These are product categories of interest, not a claim of category-specific training or guaranteed reconstruction quality.</p>
    </section>

    <div className="model-details-grid">
      <section aria-labelledby="historical-metrics-title">
        <p className="dash-kicker">RECONSTRUCTION RESEARCH</p>
        <h2 id="historical-metrics-title">Research architecture</h2>
        <dl className="model-evaluation">{metrics.map((metric) => <MetricExplanation key={metric.label} metric={metric} />)}</dl>
        <p className="model-context">This architecture is preserved for future model training; live results depend on the available reconstruction service.</p>
      </section>
      <section className="model-limitation" aria-labelledby="service-status-title">
        <p className="dash-kicker">LIVE SERVICE</p>
        <h2 id="service-status-title">{serviceState === 'ready' ? 'Reconstruction service is ready' : serviceState === 'checking' ? 'Checking reconstruction readiness' : 'Reconstruction service is unavailable'}</h2>
        <p role="status">{serviceState === 'ready'
          ? 'The authenticated image endpoint is ready to generate a new prediction from one RGB image.'
          : serviceState === 'checking'
            ? 'Checking whether the reconstruction service is available.'
            : 'The reconstruction service is not ready. Try checking again shortly.'}</p>
        {serviceState !== 'ready' && <button type="button" className="dash-text-link" onClick={() => { void refreshServiceState() }} disabled={serviceState === 'checking'}>Check service again</button>}
        <Link className="dash-text-link" to="/reconstruct">Open image reconstruction <Arrow diagonal /></Link>
      </section>
    </div>
  </section>
}
