import logging
from typing import Optional, List, Dict, Callable, TypeVar

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing_extensions import Annotated

from concurrency import run_cpu
from models import ServiceType

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/database", tags=["database"])

T = TypeVar("T")

MAX_TABLES = 500
MAX_ERROR_LENGTH = 300

TableName = Annotated[str, Field(max_length=300)]
TableList = Annotated[List[TableName], Field(max_length=MAX_TABLES)]


class DBConnectRequest(BaseModel):
    db_type: str = Field("mssql", max_length=20)
    server: str = Field("", max_length=255)
    port: Optional[int] = Field(None, ge=1, le=65535)
    database: str = Field(max_length=1024)
    username: Optional[str] = Field(None, max_length=256)
    password: Optional[str] = Field(None, max_length=1024)
    auth_type: str = Field("sql", max_length=20)


class DBSchemaRequest(DBConnectRequest):
    tables: TableList


class DBGenerateServiceRequest(DBConnectRequest):
    tables: TableList
    operations: Annotated[Dict[TableName, Annotated[List[str], Field(max_length=10)]], Field(max_length=MAX_TABLES)]
    service_name: str = Field(max_length=64)
    service_type: ServiceType = ServiceType.REST
    namespace: str = Field("http://example.com/service", max_length=200)


def _redact(error: Exception, request: DBConnectRequest) -> str:
    """保留驅動程式的錯誤原因方便排錯，但遮蔽密碼並限制長度。"""
    message = str(error)
    if request.password:
        message = message.replace(request.password, "***")
    return message[:MAX_ERROR_LENGTH]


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
        raise HTTPException(status_code=400, detail=_redact(e, request))

    try:
        return action(conn)
    except HTTPException:
        raise
    except ValueError as e:  # 包含 pydantic ValidationError
        raise HTTPException(status_code=400, detail=_redact(e, request))
    except Exception as e:
        logger.error("Database operation failed: %s", _redact(e, request))
        raise HTTPException(status_code=500, detail="資料庫操作失敗，詳細原因請查看後端日誌")
    finally:
        conn.close()


async def _run_db(request: DBConnectRequest, action: Callable[[object], T]) -> T:
    """SQLite 是本機 CPU 密集工作；其他資料庫主要在等網路，走一般執行緒池。"""
    def work():
        return _with_connection(request, action)

    if request.db_type == "sqlite":
        return await run_cpu(work)
    return await run_in_threadpool(work)


@router.post("/connect")
async def database_connect(request: DBConnectRequest):
    from db_connector import get_tables
    tables = await _run_db(request, lambda conn: get_tables(conn, request.db_type))
    return {"tables": tables}


@router.post("/schema")
async def database_schema(request: DBSchemaRequest):
    from db_connector import get_columns_bulk

    def _load(conn):
        # 內容都是基本型別，直接序列化可省下 jsonable_encoder 的遞迴走訪
        return JSONResponse({"schema": get_columns_bulk(conn, request.tables, request.db_type)})

    return await _run_db(request, _load)


@router.post("/generate-service")
async def database_generate_service(request: DBGenerateServiceRequest):
    from db_connector import get_columns_bulk
    from db_to_service import build_service_from_schema

    def _generate(conn):
        schema = get_columns_bulk(conn, request.tables, request.db_type)
        service = build_service_from_schema(
            schema=schema,
            operations=request.operations,
            service_name=request.service_name,
            service_type=request.service_type,
            namespace=request.namespace,
        )
        return JSONResponse(service.model_dump(mode="json"))

    return await _run_db(request, _generate)
