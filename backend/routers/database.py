from typing import Optional, List, Dict, Callable, TypeVar

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/api/database", tags=["database"])

T = TypeVar("T")


class DBConnectRequest(BaseModel):
    db_type: str = "mssql"
    server: str = ""
    port: Optional[int] = None
    database: str
    username: Optional[str] = None
    password: Optional[str] = None
    auth_type: str = "sql"


class DBSchemaRequest(DBConnectRequest):
    tables: List[str]


class DBGenerateServiceRequest(DBConnectRequest):
    tables: List[str]
    operations: Dict[str, List[str]]
    service_name: str
    service_type: str = "REST"
    namespace: str = "http://example.com/service"


def _with_connection(request: DBConnectRequest, action: Callable[[object], T]) -> T:
    """Opens a DB connection for the request, runs `action(conn)`, and always closes it."""
    from db_connector import get_connection
    try:
        conn = get_connection(
            request.db_type, request.server, request.port, request.database,
            request.username, request.password, request.auth_type,
        )
    except ImportError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    try:
        return action(conn)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()


@router.post("/connect")
def database_connect(request: DBConnectRequest):
    from db_connector import get_tables
    tables = _with_connection(request, lambda conn: get_tables(conn, request.db_type))
    return {"tables": tables}


@router.post("/schema")
def database_schema(request: DBSchemaRequest):
    from db_connector import get_columns

    def _load_schema(conn):
        return {table: get_columns(conn, table, request.db_type) for table in request.tables}

    return {"schema": _with_connection(request, _load_schema)}


@router.post("/generate-service")
def database_generate_service(request: DBGenerateServiceRequest):
    from db_connector import get_columns
    from db_to_service import build_service_from_schema

    def _generate(conn):
        schema = {table: get_columns(conn, table, request.db_type) for table in request.tables}
        return build_service_from_schema(
            schema=schema,
            operations=request.operations,
            service_name=request.service_name,
            service_type=request.service_type,
            namespace=request.namespace,
        )

    service = _with_connection(request, _generate)
    return service.model_dump()
