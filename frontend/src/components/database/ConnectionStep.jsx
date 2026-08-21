import React from 'react'
import { DB_DEFAULT_PORTS, DB_LABELS } from './constants.js'

export default function ConnectionStep({ conn, setConn, onDbTypeChange, connecting, connError, onConnect, dt }) {
  const isSQLite = conn.db_type === 'sqlite'
  const isMSSQL = conn.db_type === 'mssql'

  return (
    <div>
      <div className="section-header">
        <div>
          <div className="section-title">{dt('connectionTitle')}</div>
          <div className="section-description">{dt('connectionDesc')}</div>
        </div>
      </div>

      <div className="card">
        <div className="form-group">
          <label className="form-label">{dt('dbType')}</label>
          <div className="radio-group" style={{ flexWrap: 'wrap', gap: '0.5rem' }}>
            {Object.entries(DB_LABELS).map(([val, label]) => (
              <label key={val} className="radio-label">
                <input
                  type="radio"
                  name="db_type"
                  value={val}
                  checked={conn.db_type === val}
                  onChange={() => onDbTypeChange(val)}
                />
                <span className="radio-text">{label}</span>
              </label>
            ))}
          </div>
        </div>

        {isSQLite ? (
          <div className="form-group">
            <label className="form-label">
              {dt('filePath')} <span className="required">*</span>
            </label>
            <input
              className="form-input"
              placeholder={dt('filePathPlaceholder')}
              value={conn.database}
              onChange={e => setConn(c => ({ ...c, database: e.target.value }))}
            />
          </div>
        ) : (
          <>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label">
                  {dt('server')} <span className="required">*</span>
                </label>
                <input
                  className="form-input"
                  placeholder={dt('serverPlaceholder')}
                  value={conn.server}
                  onChange={e => setConn(c => ({ ...c, server: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label">{dt('port')}</label>
                <input
                  className="form-input"
                  placeholder={DB_DEFAULT_PORTS[conn.db_type]}
                  value={conn.port}
                  onChange={e => setConn(c => ({ ...c, port: e.target.value }))}
                  type="number"
                />
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">
                {dt('database')} <span className="required">*</span>
              </label>
              <input
                className="form-input"
                placeholder={dt('databasePlaceholder')}
                value={conn.database}
                onChange={e => setConn(c => ({ ...c, database: e.target.value }))}
              />
            </div>

            {isMSSQL && (
              <div className="form-group">
                <label className="form-label">{dt('authType')}</label>
                <div className="radio-group">
                  <label className="radio-label">
                    <input type="radio" name="auth_type" value="sql"
                      checked={conn.auth_type === 'sql'}
                      onChange={() => setConn(c => ({ ...c, auth_type: 'sql' }))} />
                    <span className="radio-text">{dt('authSQL')}</span>
                  </label>
                  <label className="radio-label">
                    <input type="radio" name="auth_type" value="windows"
                      checked={conn.auth_type === 'windows'}
                      onChange={() => setConn(c => ({ ...c, auth_type: 'windows' }))} />
                    <span className="radio-text">{dt('authWindows')}</span>
                  </label>
                </div>
              </div>
            )}

            {(!isMSSQL || conn.auth_type === 'sql') && (
              <div className="form-row">
                <div className="form-group">
                  <label className="form-label">{dt('username')}</label>
                  <input
                    className="form-input"
                    placeholder={dt('usernamePlaceholder')}
                    value={conn.username}
                    onChange={e => setConn(c => ({ ...c, username: e.target.value }))}
                    autoComplete="username"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">{dt('password')}</label>
                  <input
                    className="form-input"
                    type="password"
                    placeholder="••••••••"
                    value={conn.password}
                    onChange={e => setConn(c => ({ ...c, password: e.target.value }))}
                    autoComplete="current-password"
                  />
                </div>
              </div>
            )}
          </>
        )}

        {connError && <div className="alert alert-error">{connError}</div>}

        <button className="btn btn-primary" onClick={onConnect} disabled={connecting}>
          {connecting && <span className="spinner" />}
          {connecting ? dt('connecting') : dt('connect')}
        </button>
      </div>
    </div>
  )
}
