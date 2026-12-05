"""產出專案能否編譯/載入的回歸測試（以 Go、Maven 實際編譯時發現的問題為案例）。"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest

from generators import get_generator
from models import ServiceDefinition


@pytest.fixture
def service():
    return ServiceDefinition.model_validate({
        "service_name": "Shop", "service_type": "BOTH",
        "models": [
            {"name": "Wrapper", "fields": [{"name": "items", "type": "List[Item]"}]},
            {"name": "Item", "fields": [{"name": "createdAt", "type": "datetime"}]},
        ],
        "methods": [
            {"name": "getItem", "path": "/item/{id}", "return_type": "Item",
             "parameters": [{"name": "id", "type": "int", "location": "path"}]},
            {"name": "listWrappers", "path": "/wrappers", "return_type": "List[Wrapper]"},
        ],
    })


def _files(framework, service):
    return get_generator(framework, service).generate()


def _find(files, suffix):
    return next(c for p, c in files.items() if p.endswith(suffix))


@pytest.mark.parametrize("framework", ["rest-go-gin", "rest-go-echo"])
def test_go_handlers_qualify_and_import_models(framework, service):
    handlers = _find(_files(framework, service), "_handler.go")
    assert '"github.com/shop/models"' in handlers
    assert "result := models.Item{}" in handlers
    assert "result := []models.Wrapper{}" in handlers
    # 只有模型欄位用到時間型別時，handler 不可匯入未使用的 time
    assert '"time"' not in handlers


@pytest.mark.parametrize("framework", ["rest-go-gin", "rest-go-echo"])
def test_go_handlers_skip_unused_model_import(framework):
    plain = ServiceDefinition.model_validate({
        "service_name": "Plain", "service_type": "REST",
        "models": [{"name": "Unused", "fields": []}],
        "methods": [{"name": "ping", "path": "/ping", "return_type": "string"}],
    })
    assert "/models" not in _find(_files(framework, plain), "_handler.go")


def test_go_soap_returns_zero_struct_and_tags_fields(service):
    code = _find(_files("soap-go", service), "service.go")
    assert "return Item{}" in code and "return nil" not in code
    assert '`xml:"createdAt"`' in code


def test_spring_boot_application_file_matches_class_name(service):
    files = _files("rest-java-spring-boot", service)
    assert "public class ShopApplication" in _find(files, "/ShopApplication.java")


@pytest.mark.parametrize("framework", ["soap-java-spring-ws", "soap-java-cxf"])
def test_java_soap_uses_jakarta_and_imports_models(framework, service):
    files = _files(framework, service)
    java = {p: c for p, c in files.items() if p.endswith(".java")}
    assert not any(re.search(r"import javax\.(jws|xml\.ws|xml\.bind)", c) for c in java.values())
    for name in ("Item", "Wrapper"):
        assert f"src/main/java/com/shop/model/{name}.java" in java
        assert any(f"import com.shop.model.{name};" in c for c in java.values())


def test_spyne_service_declares_arguments_and_orders_models(service):
    code = _find(_files("soap-python-spyne", service), "service.py")
    assert "@rpc(Integer, _returns=Item)" in code
    assert code.index("class Item(") < code.index("class Wrapper(")
