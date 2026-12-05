"""Pydantic 資料模型。

這些欄位會被各生成器直接嵌入原始碼、XML、JSON 與 ZIP 路徑，
因此在這個唯一入口做白名單驗證，生成器本身不需要再逐一跳脫。
"""
import re
import unicodedata
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field as PydanticField, field_validator, model_validator
from typing_extensions import Annotated

MAX_METHODS = 3000
MAX_MODELS = 600
MAX_FIELDS = 1000
MAX_PARAMETERS = 100
MAX_MEMBERS_TOTAL = 60000
MAX_DESCRIPTION = 500

IDENTIFIER = r"[^\W\d]\w{0,63}"
_IDENTIFIER_RE = re.compile(IDENTIFIER)
_TYPE_RE = re.compile(rf"List\[{IDENTIFIER}\]|{IDENTIFIER}(\[\])?")
_SERVICE_NAME_RE = re.compile(r"[^\W\d][\w \-]{0,63}")
_PATH_RE = re.compile(r"/[\w\-./{}:~]{0,199}")
_NAMESPACE_RE = re.compile(r"[\w\-./:#%~]{1,200}")
_VERSION_RE = re.compile(r"[A-Za-z0-9._\-+]{1,32}")
HTTP_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS")

# 描述是自由文字，保留可讀性：把會跳出字串／註解／標籤的字元換成全形
_UNSAFE_TEXT = str.maketrans({
    '"': "”", "'": "’", "\\": "＼", "`": "‘", "$": "＄", "&": "＆",
    "<": "＜", ">": "＞", "{": "（", "}": "）",
})


def _require(pattern: "re.Pattern", value: str, what: str) -> str:
    if not pattern.fullmatch(value):
        raise ValueError(f"{what}格式不合法: {value[:40]!r}")
    return value


def check_identifier(value: str) -> str:
    return _require(_IDENTIFIER_RE, value, "名稱（僅限文字、數字、底線，且不可以數字開頭）")


def check_type(value: str) -> str:
    return _require(_TYPE_RE, value, "型別")


def clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    flat = "".join(" " if unicodedata.category(ch)[0] in "CZ" else ch for ch in value[:MAX_DESCRIPTION])
    return flat.translate(_UNSAFE_TEXT).replace("*/", "* /").strip()


class ServiceType(str, Enum):
    SOAP = "SOAP"
    REST = "REST"
    BOTH = "BOTH"


class ParameterLocation(str, Enum):
    QUERY = "query"
    PATH = "path"
    BODY = "body"
    HEADER = "header"


class _Described(BaseModel):
    description: Optional[str] = None

    @field_validator("description")
    @classmethod
    def _clean_description(cls, v):
        return clean_text(v)


class _Typed(_Described):
    name: str
    type: str  # string, int, float, boolean, date, datetime, or model name
    required: bool = True

    @field_validator("name")
    @classmethod
    def _check_name(cls, v):
        return check_identifier(v)

    @field_validator("type")
    @classmethod
    def _check_type(cls, v):
        return check_type(v)


class Parameter(_Typed):
    location: ParameterLocation = ParameterLocation.QUERY

    @field_validator("name")
    @classmethod
    def _check_name(cls, v):
        # HTTP header 名稱慣例上含連字號（例如 X-Request-Id）
        return _require(re.compile(r"[^\W\d][\w\-]{0,63}"), v, "參數名稱")


class Method(_Described):
    name: str
    parameters: Annotated[List[Parameter], PydanticField(max_length=MAX_PARAMETERS)] = []
    return_type: str = "void"
    http_method: str = "GET"
    path: str = "/"

    @field_validator("name")
    @classmethod
    def _check_name(cls, v):
        return check_identifier(v)

    @field_validator("return_type")
    @classmethod
    def _check_return_type(cls, v):
        return check_type(v.strip() or "void")

    @field_validator("http_method")
    @classmethod
    def _check_http_method(cls, v):
        upper = v.strip().upper()
        if upper not in HTTP_METHODS:
            raise ValueError(f"不支援的 HTTP 方法: {v[:20]!r}")
        return upper

    @field_validator("path")
    @classmethod
    def _check_path(cls, v):
        path = v.strip()
        if not path.startswith("/"):
            path = "/" + path
        if ".." in path.split("/"):
            raise ValueError("路徑不可包含 ..")
        return _require(_PATH_RE, path, "路徑")


class Field(_Typed):
    pass


class ModelDef(BaseModel):
    name: str
    fields: Annotated[List[Field], PydanticField(max_length=MAX_FIELDS)] = []

    @field_validator("name")
    @classmethod
    def _check_name(cls, v):
        return check_identifier(v)


class ServiceDefinition(_Described):
    service_name: str
    service_type: ServiceType
    namespace: str = "http://example.com/service"
    version: str = "1.0"
    methods: Annotated[List[Method], PydanticField(max_length=MAX_METHODS)] = []
    models: Annotated[List[ModelDef], PydanticField(max_length=MAX_MODELS)] = []

    @field_validator("service_name")
    @classmethod
    def _check_service_name(cls, v):
        return _require(_SERVICE_NAME_RE, v.strip(), "服務名稱")

    @field_validator("namespace")
    @classmethod
    def _check_namespace(cls, v):
        value = "-".join(v.split()) or "http://example.com/service"
        return _require(_NAMESPACE_RE, value, "命名空間")

    @field_validator("version")
    @classmethod
    def _check_version(cls, v):
        return _require(_VERSION_RE, v.strip() or "1.0", "版本號")

    @model_validator(mode="after")
    def _check_total_size(self):
        total = sum(len(m.parameters) for m in self.methods) + sum(len(m.fields) for m in self.models)
        if total > MAX_MEMBERS_TOTAL:
            raise ValueError(f"參數與欄位總數不可超過 {MAX_MEMBERS_TOTAL}")
        return self


class GenerateRequest(BaseModel):
    service: ServiceDefinition
    framework: Annotated[str, PydanticField(max_length=64)]


class GenerateTestsRequest(BaseModel):
    service: ServiceDefinition
    test_types: Annotated[List[str], PydanticField(max_length=10)]  # "soap-xml", "soapui", "postman"
