"""安全性與效能設計的回歸測試。"""
import io
import os
import sqlite3
import sys
import types
import zipfile
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import config
from archive import ByteLRUCache, build_zip
from db_connector import get_columns, get_columns_bulk, get_connection
from db_to_service import build_service_from_schema
from generators import FRAMEWORKS, get_generator
from main import app
from models import Method, ModelDef, Parameter, ServiceDefinition

client = TestClient(app)


def service(**kwargs):
    return {"service_name": "Demo", "service_type": "REST", **kwargs}


class TestInputValidation:
    @pytest.mark.parametrize("overrides", [
        {"service_name": "../evil"},
        {"service_name": 'a"; filename=x'},
        {"namespace": 'http://a"><evil/>'},
        {"version": '1.0"\nimport os'},
        {"methods": [{"name": "../../evil"}]},
        {"methods": [{"name": "a():\n    pass"}]},
        {"methods": [{"name": "a", "path": '/x")\nimport os'}]},
        {"methods": [{"name": "a", "path": "/../x"}]},
        {"methods": [{"name": "a", "http_method": "GET'); evil("}]},
        {"methods": [{"name": "a", "return_type": "X; evil()"}]},
        {"models": [{"name": "M", "fields": [{"name": "a", "type": "str = __import__('os')"}]}]},
        {"models": [{"name": "../M"}]},
    ])
    def test_rejects_injection(self, overrides):
        response = client.post("/api/generate", json={"service": service(**overrides), "framework": "rest-python-fastapi"})
        assert response.status_code == 422
        assert isinstance(response.json()["detail"], str)

    def test_description_cannot_break_out_of_literals(self):
        text = ServiceDefinition(**service(description='a"\n\'b\\ ${x} #{y} */ <z> `c`')).description
        assert not set(text) & set('"\'\\`$<>{}\n')
        assert "*/" not in text

    def test_chinese_description_is_preserved(self):
        assert ServiceDefinition(**service(description="訂單查詢服務")).description == "訂單查詢服務"

    def test_header_parameter_may_contain_hyphen(self):
        assert Parameter(name="X-Request-Id", type="string", location="header").name == "X-Request-Id"

    def test_method_count_is_limited(self):
        with pytest.raises(ValidationError):
            ServiceDefinition(**service(methods=[Method(name="a")] * 3001))


class TestHttpHardening:
    def test_unknown_host_rejected(self):
        assert client.get("/api/frameworks", headers={"Host": "attacker.example"}).status_code == 400

    def test_security_headers(self):
        assert client.get("/api/frameworks").headers["x-content-type-options"] == "nosniff"

    def test_oversized_body_rejected(self):
        response = client.post("/api/generate", content=b"x" * (config.MAX_BODY_BYTES + 1),
                               headers={"Content-Type": "application/json"})
        assert response.status_code == 413

    def test_oversized_chunked_body_rejected(self):
        chunks = (b"x" * 1024 * 1024 for _ in range(config.MAX_BODY_BYTES // (1024 * 1024) + 2))
        response = client.post("/api/generate", content=chunks, headers={"Content-Type": "application/json"})
        assert response.status_code == 413

    def test_unicode_service_name_downloads(self):
        response = client.post("/api/generate", json={"service": service(service_name="訂單服務"),
                                                      "framework": "rest-python-fastapi"})
        assert response.status_code == 200
        assert "filename*=UTF-8''%E8%A8%82" in response.headers["content-disposition"]


class TestArchive:
    @pytest.mark.parametrize("path", ["../x", "a/../../x", "/etc/x", "C:/x", "a\\..\\x"])
    def test_zip_slip_blocked(self, path):
        with pytest.raises(ValueError):
            build_zip({path: ""})

    def test_cache_evicts_by_size(self):
        cache = ByteLRUCache(10)
        calls = []
        make = lambda key: cache.get_or_create(key, lambda: calls.append(key) or b"123456")
        make("a"), make("a"), make("b"), make("a")
        assert calls == ["a", "b", "a"]

    @pytest.mark.parametrize("framework", [f["id"] for f in FRAMEWORKS])
    def test_every_generator_produces_safe_paths(self, framework, rest_service):
        data = build_zip(get_generator(framework, rest_service).generate())
        assert zipfile.ZipFile(io.BytesIO(data)).testzip() is None


class TestGeneratedDefaults:
    @pytest.mark.parametrize("framework,forbidden", [
        ("rest-python-flask", "debug=True"),
        ("soap-python-spyne", "debug=True"),
        ("rest-python-django", "DEBUG = True"),
        ("rest-python-django", 'ALLOWED_HOSTS = ["*"]'),
        ("soap-csharp-wcf", "IncludeExceptionDetailInFaults = true"),
        ("rest-csharp-aspnet", "AllowAnyOrigin"),
        ("rest-nodejs-express", "app.use(cors());"),
        ("rest-nodejs-nestjs", "app.enableCors();"),
        ("rest-nodejs-fastify", "origin: true"),
        ("rest-php-slim", "addErrorMiddleware(true"),
    ])
    def test_insecure_default_removed(self, framework, forbidden, rest_service):
        assert forbidden not in "".join(get_generator(framework, rest_service).generate().values())

    @pytest.mark.parametrize("framework", [f["id"] for f in FRAMEWORKS if "python" in f["id"]])
    def test_generated_python_compiles(self, framework, rest_service):
        for path, content in get_generator(framework, rest_service).generate().items():
            if path.endswith(".py"):
                compile(content, path, "exec")


class TestDatabaseSafety:
    @pytest.fixture
    def sqlite_db(self, tmp_path):
        path = tmp_path / "t.db"
        connection = sqlite3.connect(path)
        connection.execute("CREATE TABLE a (id integer primary key, name varchar(10) not null)")
        connection.execute('CREATE TABLE "order items" ("line no" integer, "line-no" text)')
        connection.commit()
        connection.close()
        return path

    def test_missing_file_is_not_created(self, tmp_path):
        target = tmp_path / "new.db"
        with pytest.raises(ValueError):
            get_connection("sqlite", "", None, str(target), None, None)
        assert not target.exists()

    def test_non_sqlite_file_rejected(self, tmp_path):
        target = tmp_path / "secret.txt"
        target.write_text("secret")
        with pytest.raises(ValueError):
            get_connection("sqlite", "", None, str(target), None, None)

    def test_unc_path_rejected(self):
        with pytest.raises(ValueError):
            get_connection("sqlite", "", None, r"\\attacker\share\x.db", None, None)

    def test_sqlite_root_restriction(self, sqlite_db, tmp_path):
        with patch.object(config, "SQLITE_ROOT", str(tmp_path / "elsewhere")):
            with pytest.raises(ValueError):
                get_connection("sqlite", "", None, str(sqlite_db), None, None)

    def test_connection_is_read_only(self, sqlite_db):
        connection = get_connection("sqlite", "", None, str(sqlite_db), None, None)
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("DELETE FROM a")
        connection.close()

    def test_bulk_matches_single_and_resists_injection(self, sqlite_db):
        connection = get_connection("sqlite", "", None, str(sqlite_db), None, None)
        names = ["order items", "a", 'a") --', "missing"]
        bulk = get_columns_bulk(connection, names, "sqlite")
        assert list(bulk) == names
        assert bulk == {name: get_columns(connection, name, "sqlite") for name in names}
        assert bulk['a") --'] == []
        connection.close()

    def test_database_names_become_valid_identifiers(self, sqlite_db):
        connection = get_connection("sqlite", "", None, str(sqlite_db), None, None)
        schema = get_columns_bulk(connection, ["order items"], "sqlite")
        connection.close()
        result = build_service_from_schema(schema, {}, "S", "REST")
        assert [f.name for f in result.models[0].fields] == ["line_no", "line_no_2"]
        assert [f.type for f in result.models[0].fields] == ["int", "string"]

    def test_same_table_name_in_two_schemas(self):
        column = [{"name": "id", "service_type": "integer", "is_nullable": False, "is_primary_key": True}]
        result = build_service_from_schema({"dbo.User": column, "audit.User": column}, {}, "S", "REST")
        assert [m.name for m in result.models] == ["User", "User_2"]

    def test_mssql_connection_string_cannot_be_injected(self):
        captured = []
        fake = types.SimpleNamespace(
            Error=RuntimeError,
            drivers=lambda: ["ODBC Driver 18 for SQL Server"],
            connect=lambda text, **kwargs: captured.append(text),
        )
        with patch.dict("sys.modules", {"pyodbc": fake}):
            get_connection("mssql", "localhost", None, "db", "sa", "p};Trusted_Connection=yes", "sql")
        assert "PWD={p}};Trusted_Connection=yes};" in captured[0]

    def test_password_is_redacted_from_errors(self):
        payload = {"db_type": "mysql", "server": "h", "database": "d", "password": "TopSecret123"}
        with patch("db_connector.get_connection", side_effect=Exception("bad TopSecret123")):
            response = client.post("/api/database/connect", json=payload)
        assert "TopSecret123" not in response.json()["detail"]


class TestBulkQueriesForServerDatabases:
    """沒有實體資料庫，以 mock cursor 驗證參數與結果對應。"""

    @pytest.mark.parametrize("db_type,table,row", [
        ("mssql", "dbo.Product", ("dbo", "product", "Id", "int", "NO", None, 1)),
        ("postgresql", "public.product", ("public", "product", "Id", "integer", "NO", None, 1)),
        ("mysql", "product", ("product", "Id", "int", "NO", None, 1)),
    ])
    def test_single_query_for_many_tables(self, db_type, table, row):
        connection = MagicMock()
        cursor = connection.cursor.return_value
        cursor.fetchall.return_value = [row]
        names = [table] + [f"{table}{i}" for i in range(49)]
        result = get_columns_bulk(connection, names, db_type)
        assert cursor.execute.call_count == 1
        assert result[table][0]["name"] == "Id"
        assert result[table][0]["is_primary_key"] is True
        query, *params = cursor.execute.call_args.args
        if db_type != "mssql":
            params = list(params[0])
        assert query.count("?" if db_type == "mssql" else "%s") == len(params)
