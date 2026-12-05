"""List[X] 回傳型別（資料庫匯入的 getAll）在各生成器的輸出。"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from db_to_service import build_service_from_schema
from generators import FRAMEWORKS, get_generator
from generators.base import list_item


@pytest.fixture
def imported_service():
    columns = [{"name": "id", "service_type": "integer", "is_nullable": False, "is_primary_key": True}]
    return build_service_from_schema({"product": columns}, {}, "Shop", "BOTH")


def _output(framework, service):
    return get_generator(framework, service).generate()


@pytest.mark.parametrize("value,expected", [("List[A]", "A"), ("A[]", "A"), ("A", None), ("List", None)])
def test_list_item(value, expected):
    assert list_item(value) == expected


@pytest.mark.parametrize("framework", [f["id"] for f in FRAMEWORKS])
def test_raw_list_syntax_never_reaches_non_python_code(framework, imported_service):
    for path, content in _output(framework, imported_service).items():
        if not path.endswith((".md", ".py")):
            assert "List[" not in content, path


@pytest.mark.parametrize("framework", ["rest-python-fastapi", "rest-python-flask"])
def test_python_imports_list(framework, imported_service):
    for path, content in _output(framework, imported_service).items():
        if path.endswith(".py") and "List[" in content:
            assert re.search(r"^from typing import .*\bList\b", content, re.M), path


@pytest.mark.parametrize("framework", ["soap-java-spring-ws", "soap-go", "soap-nodejs-soap", "soap-php"])
def test_list_result_is_unbounded_in_schema(framework, imported_service):
    schemas = "".join(c for p, c in _output(framework, imported_service).items() if p.endswith((".wsdl", ".xsd")))
    assert 'name="result" type="tns:Product" minOccurs="0" maxOccurs="unbounded"' in schemas


def test_nestjs_imports_every_dto_it_uses(imported_service):
    files = _output("rest-nodejs-nestjs", imported_service)
    for suffix in ("service.ts", "controller.ts"):
        content = next(c for p, c in files.items() if p.endswith(suffix))
        assert "import { ProductDto } from './dto/Product.dto';" in content
        assert "Promise<ProductDto[]>" in content
        assert not re.search(r"\bProduct\b(?!\.dto)[\[\]>]", content)
