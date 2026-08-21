export const ALL_OPS = ['getAll', 'getById', 'create', 'update', 'delete']

export const OP_LABELS = {
  getAll:   { en: 'Get All',    zh: '查詢全部' },
  getById:  { en: 'Get By ID',  zh: '依 ID 查詢' },
  create:   { en: 'Create',     zh: '新增' },
  update:   { en: 'Update',     zh: '更新' },
  delete:   { en: 'Delete',     zh: '刪除' },
}

export const OP_METHOD = {
  getAll: 'GET', getById: 'GET', create: 'POST', update: 'PUT', delete: 'DELETE'
}

export const DB_DEFAULT_PORTS = {
  mssql: '1433',
  mysql: '3306',
  postgresql: '5432',
  sqlite: '',
}

export const DB_LABELS = {
  mssql:      'MS SQL Server',
  mysql:      'MySQL / MariaDB',
  postgresql: 'PostgreSQL',
  sqlite:     'SQLite',
}

export const initialConn = {
  db_type: 'mssql',
  server: '', port: '1433', database: '',
  username: '', password: '', auth_type: 'sql',
}
