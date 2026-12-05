import React from 'react'

function shouldShowSchema(tbl, dbType) {
  if (dbType === 'mssql') return tbl.schema !== 'dbo'
  if (dbType === 'postgresql') return tbl.schema !== 'public'
  return false
}

export default function TableSelectionStep({
  conn, tables, selectedTables, onToggleTable, onToggleAll,
  loadingSchema, connError, onPrev, onNext, lang, dt, t,
}) {
  const allSelected = selectedTables.length === tables.length && tables.length > 0
  const selectedSet = new Set(selectedTables)

  return (
    <div>
      <div className="section-header">
        <div>
          <div className="section-title">{dt('selectTablesTitle')}</div>
          <div className="section-description">
            {dt('selectTablesDesc')} &mdash; {lang === 'zh-TW'
              ? `已連線至 ${conn.database}`
              : `Connected to ${conn.database}`}
          </div>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={onToggleAll}>
          {allSelected ? dt('deselectAll') : dt('selectAll')}
        </button>
      </div>

      {tables.length === 0 ? (
        <div className="empty-state">{dt('noTables')}</div>
      ) : (
        <div className="db-table-grid">
          {tables.map(tbl => {
            const selected = selectedSet.has(tbl.full_name)
            return (
              <label key={tbl.full_name} className={`db-table-card${selected ? ' selected' : ''}`}>
                <input
                  type="checkbox"
                  checked={selected}
                  onChange={() => onToggleTable(tbl.full_name)}
                />
                <div className="db-table-card-content">
                  <span className="db-table-name">{tbl.table_name}</span>
                  {shouldShowSchema(tbl, conn.db_type) && (
                    <span className="db-table-schema">{tbl.schema}</span>
                  )}
                </div>
              </label>
            )
          })}
        </div>
      )}

      {selectedTables.length > 0 && (
        <div className="alert alert-info" style={{ marginTop: '1rem' }}>
          {lang === 'zh-TW'
            ? `已選擇 ${selectedTables.length} 個資料表`
            : `${selectedTables.length} table(s) selected`}
        </div>
      )}

      {connError && <div className="alert alert-error" style={{ marginTop: '0.5rem' }}>{connError}</div>}

      <div className="nav-buttons" style={{ marginTop: '1.5rem' }}>
        <button className="btn btn-secondary" onClick={onPrev}>{t('prev')}</button>
        <button
          className="btn btn-primary"
          onClick={onNext}
          disabled={selectedTables.length === 0 || loadingSchema}
        >
          {loadingSchema && <span className="spinner" />}
          {loadingSchema ? dt('loadingSchema') : dt('nextOps')}
        </button>
      </div>
    </div>
  )
}
