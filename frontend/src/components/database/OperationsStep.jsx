import React, { memo } from 'react'
import { ALL_OPS, OP_LABELS, OP_METHOD } from './constants.js'

const NONE = []

const TableCard = memo(function TableCard({ fullName, cols, ops, onToggleOp, onToggleAllOps, lang, dt }) {
  const display = fullName.split('.').pop()
  const allChecked = ops.length === ALL_OPS.length

  return (
    <div className="card" style={{ marginBottom: '1rem' }}>
      <div className="card-header">
        <div>
          <div className="card-subtitle">{display}</div>
          <div className="db-col-preview">
            {cols.map(c => (
              <span key={c.name} className={`db-col-tag${c.is_primary_key ? ' pk' : ''}`}>
                {c.name}
                <em>{c.sql_type}</em>
                {c.is_primary_key && <strong>PK</strong>}
              </span>
            ))}
          </div>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={() => onToggleAllOps(fullName)}>
          {allChecked ? dt('deselectAll') : dt('selectAll')}
        </button>
      </div>

      <div className="db-ops-grid">
        {ALL_OPS.map(op => {
          const checked = ops.includes(op)
          const opLabel = OP_LABELS[op][lang === 'zh-TW' ? 'zh' : 'en']
          return (
            <label key={op} className={`db-op-card${checked ? ' selected' : ''}`}>
              <input type="checkbox" checked={checked}
                onChange={() => onToggleOp(fullName, op)} />
              <div className="db-op-info">
                <span className={`db-op-method db-op-${OP_METHOD[op].toLowerCase()}`}>
                  {OP_METHOD[op]}
                </span>
                <span className="db-op-label">{opLabel}</span>
              </div>
            </label>
          )
        })}
      </div>
    </div>
  )
}, (prev, next) =>
  // dt 每次 render 都是新函式，內容只隨 lang 改變
  prev.fullName === next.fullName && prev.cols === next.cols && prev.ops === next.ops &&
  prev.lang === next.lang && prev.onToggleOp === next.onToggleOp &&
  prev.onToggleAllOps === next.onToggleAllOps
)

export default function OperationsStep({
  serviceName, setServiceName, serviceType, setServiceType,
  selectedTables, schema, operations, onToggleOp, onToggleAllOps,
  genError, generating, onPrev, onGenerate, lang, dt, t,
}) {
  return (
    <div>
      <div className="section-header">
        <div>
          <div className="section-title">{dt('opsTitle')}</div>
          <div className="section-description">{dt('opsDesc')}</div>
        </div>
      </div>

      <div className="card">
        <div className="form-row">
          <div className="form-group">
            <label className="form-label">
              {t('serviceName')} <span className="required">*</span>
            </label>
            <input
              className="form-input"
              placeholder={lang === 'zh-TW' ? '例如 ProductService' : 'e.g. ProductService'}
              value={serviceName}
              onChange={e => setServiceName(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label">{t('serviceType')}</label>
            <div className="radio-group">
              {['REST', 'SOAP', 'BOTH'].map(st => (
                <label key={st} className="radio-label">
                  <input type="radio" name="svcType" value={st}
                    checked={serviceType === st}
                    onChange={() => setServiceType(st)} />
                  <span className="radio-text">{st}</span>
                </label>
              ))}
            </div>
          </div>
        </div>
      </div>

      {selectedTables.map(fullName => (
        <TableCard
          key={fullName}
          fullName={fullName}
          cols={schema[fullName] || NONE}
          ops={operations[fullName] || NONE}
          onToggleOp={onToggleOp}
          onToggleAllOps={onToggleAllOps}
          lang={lang}
          dt={dt}
        />
      ))}

      {genError && <div className="alert alert-error">{genError}</div>}

      <div className="nav-buttons">
        <button className="btn btn-secondary" onClick={onPrev}>{t('prev')}</button>
        <button className="btn btn-primary" onClick={onGenerate} disabled={generating}>
          {generating && <span className="spinner" />}
          {generating ? dt('generating') : dt('generateService')}
        </button>
      </div>
    </div>
  )
}
