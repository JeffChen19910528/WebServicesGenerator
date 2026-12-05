import React, { useCallback, useState } from 'react'
import { connectDatabase, loadDatabaseSchema, generateDatabaseService } from '../api/client.js'
import { useLanguage } from '../i18n/LanguageContext.jsx'
import FrameworkSelector from './FrameworkSelector.jsx'
import DownloadPanel from './DownloadPanel.jsx'
import StepIndicator from './StepIndicator.jsx'
import ConnectionStep from './database/ConnectionStep.jsx'
import TableSelectionStep from './database/TableSelectionStep.jsx'
import OperationsStep from './database/OperationsStep.jsx'
import { ALL_OPS, DB_DEFAULT_PORTS, DB_LABELS, initialConn } from './database/constants.js'

function buildConnectionPayload(conn, extra = {}) {
  const isSQLite = conn.db_type === 'sqlite'
  return {
    db_type: conn.db_type,
    server: conn.server,
    port: conn.port ? parseInt(conn.port) : null,
    database: conn.database,
    username: (!isSQLite && conn.auth_type === 'sql') ? conn.username : null,
    password: (!isSQLite && conn.auth_type === 'sql') ? conn.password : null,
    auth_type: conn.auth_type,
    ...extra,
  }
}

export default function DatabaseWizard({ frameworks, onBack }) {
  const { lang, t } = useLanguage()
  const dt = (key) => t('db_' + key) || key

  const [step, setStep] = useState(1)
  const [conn, setConn] = useState(initialConn)
  const [connecting, setConnecting] = useState(false)
  const [connError, setConnError] = useState(null)

  const [tables, setTables] = useState([])
  const [selectedTables, setSelectedTables] = useState([])

  const [schema, setSchema] = useState({})
  const [operations, setOperations] = useState({})
  const [loadingSchema, setLoadingSchema] = useState(false)

  const [serviceName, setServiceName] = useState('')
  const [serviceType, setServiceType] = useState('REST')

  const [generating, setGenerating] = useState(false)
  const [generatedService, setGeneratedService] = useState(null)
  const [genError, setGenError] = useState(null)

  const [selectedFrameworks, setSelectedFrameworks] = useState([])

  const stepLabels = lang === 'zh-TW'
    ? ['連線設定', '選擇資料表', '操作設定', '選擇框架', '下載']
    : ['Connection', 'Select Tables', 'Operations', 'Frameworks', 'Download']

  const isSQLite = conn.db_type === 'sqlite'

  function handleDbTypeChange(newType) {
    setConn(c => ({
      ...c,
      db_type: newType,
      port: DB_DEFAULT_PORTS[newType],
      auth_type: 'sql',
    }))
  }

  // ── Step 1: Connect ──────────────────────────────────────────
  async function handleConnect() {
    if (!isSQLite && !conn.server) {
      setConnError(lang === 'zh-TW' ? '請填寫伺服器位址' : 'Server address is required')
      return
    }
    if (!conn.database) {
      setConnError(lang === 'zh-TW' ? '請填寫資料庫名稱' : 'Database name is required')
      return
    }
    setConnecting(true)
    setConnError(null)
    try {
      const res = await connectDatabase(buildConnectionPayload(conn))
      setTables(res.data.tables)
      setSelectedTables([])
      setStep(2)
    } catch (e) {
      setConnError(e.response?.data?.detail || (lang === 'zh-TW' ? '連線失敗，請確認連線資訊' : 'Connection failed'))
    } finally {
      setConnecting(false)
    }
  }

  // ── Step 2: Table selection ───────────────────────────────────
  function toggleTable(fullName) {
    setSelectedTables(prev =>
      prev.includes(fullName) ? prev.filter(t => t !== fullName) : [...prev, fullName]
    )
  }

  function toggleAllTables() {
    if (selectedTables.length === tables.length) {
      setSelectedTables([])
    } else {
      setSelectedTables(tables.map(t => t.full_name))
    }
  }

  async function handleLoadSchema() {
    if (selectedTables.length === 0) return
    setLoadingSchema(true)
    try {
      const payload = buildConnectionPayload(conn, { tables: selectedTables })
      const res = await loadDatabaseSchema(payload)
      setSchema(res.data.schema)
      const defaultOps = {}
      selectedTables.forEach(t => { defaultOps[t] = [...ALL_OPS] })
      setOperations(defaultOps)
      setStep(3)
    } catch (e) {
      setConnError(e.response?.data?.detail || 'Schema load failed')
    } finally {
      setLoadingSchema(false)
    }
  }

  // ── Step 3: Operations ────────────────────────────────────────
  const toggleOp = useCallback((tableName, op) => {
    setOperations(prev => {
      const ops = prev[tableName] || []
      return {
        ...prev,
        [tableName]: ops.includes(op) ? ops.filter(o => o !== op) : [...ops, op],
      }
    })
  }, [])

  const toggleAllOps = useCallback((tableName) => {
    setOperations(prev => {
      const ops = prev[tableName] || []
      return { ...prev, [tableName]: ops.length === ALL_OPS.length ? [] : [...ALL_OPS] }
    })
  }, [])

  async function handleGenerateService() {
    if (!serviceName.trim()) {
      setGenError(lang === 'zh-TW' ? '請輸入服務名稱' : 'Service name is required')
      return
    }
    setGenerating(true)
    setGenError(null)
    try {
      const payload = buildConnectionPayload(conn, {
        tables: selectedTables,
        operations,
        service_name: serviceName.trim(),
        service_type: serviceType,
        namespace: `http://example.com/${serviceName.trim().toLowerCase().replace(/\s+/g, '-')}`,
      })
      const res = await generateDatabaseService(payload)
      setGeneratedService(res.data)
      setStep(4)
    } catch (e) {
      setGenError(e.response?.data?.detail || 'Generation failed')
    } finally {
      setGenerating(false)
    }
  }

  const renderContent = () => {
    switch (step) {
      case 1:
        return (
          <ConnectionStep
            conn={conn}
            setConn={setConn}
            onDbTypeChange={handleDbTypeChange}
            connecting={connecting}
            connError={connError}
            onConnect={handleConnect}
            dt={dt}
          />
        )
      case 2:
        return (
          <TableSelectionStep
            conn={conn}
            tables={tables}
            selectedTables={selectedTables}
            onToggleTable={toggleTable}
            onToggleAll={toggleAllTables}
            loadingSchema={loadingSchema}
            connError={connError}
            onPrev={() => setStep(1)}
            onNext={handleLoadSchema}
            lang={lang}
            dt={dt}
            t={t}
          />
        )
      case 3:
        return (
          <OperationsStep
            serviceName={serviceName}
            setServiceName={setServiceName}
            serviceType={serviceType}
            setServiceType={setServiceType}
            selectedTables={selectedTables}
            schema={schema}
            operations={operations}
            onToggleOp={toggleOp}
            onToggleAllOps={toggleAllOps}
            genError={genError}
            generating={generating}
            onPrev={() => setStep(2)}
            onGenerate={handleGenerateService}
            lang={lang}
            dt={dt}
            t={t}
          />
        )
      case 4:
        return (
          <div>
            <div className="section-header">
              <div>
                <div className="section-title">{t('frameworksTitle')}</div>
                <div className="section-description">{t('frameworksDesc')}</div>
              </div>
            </div>
            <FrameworkSelector
              frameworks={frameworks}
              selected={selectedFrameworks}
              onChange={setSelectedFrameworks}
              service={generatedService}
            />
            <div className="nav-buttons">
              <button className="btn btn-secondary" onClick={() => setStep(3)}>{t('prev')}</button>
              <button
                className="btn btn-primary"
                onClick={() => setStep(5)}
                disabled={selectedFrameworks.length === 0}
              >
                {t('next')}
              </button>
            </div>
          </div>
        )
      case 5:
        return (
          <div>
            <DownloadPanel
              service={generatedService}
              selectedFrameworks={selectedFrameworks}
              frameworks={frameworks}
            />
            <div className="nav-buttons">
              <button className="btn btn-secondary" onClick={() => setStep(4)}>{t('prev')}</button>
            </div>
          </div>
        )
      default:
        return null
    }
  }

  const dbLabel = DB_LABELS[conn.db_type] || conn.db_type

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '1.5rem' }}>
        <button className="btn btn-secondary btn-sm" onClick={onBack}>
          ← {lang === 'zh-TW' ? '返回首頁' : 'Back to Home'}
        </button>
        <span style={{ color: '#64748b', fontSize: '0.875rem' }}>
          {lang === 'zh-TW'
            ? `${dbLabel} 資料庫匯入`
            : `Import from ${dbLabel}`}
        </span>
      </div>

      <StepIndicator currentStep={step} totalSteps={5} labels={stepLabels} />

      <main className="step-content">
        {renderContent()}
      </main>
    </div>
  )
}
