from abc import ABC, abstractmethod
from typing import Dict, Optional
import re
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from models import ServiceDefinition


PRIMITIVE_TYPES = {"string", "int", "float", "boolean", "date", "datetime", "void"}


_LIST_RE = re.compile(r"List\[(\w+)\]|(\w+)\[\]")


def list_item(t: str) -> Optional[str]:
    """List[X] 或 X[] 回傳元素型別 X，其他型別回傳 None。"""
    match = _LIST_RE.fullmatch(t)
    return (match.group(1) or match.group(2)) if match else None


def base_type(t: str) -> str:
    """去掉清單外層，用於判斷需要匯入哪些型別或模型。"""
    return list_item(t) or t


def max_occurs(t: str) -> str:
    """XSD 以 maxOccurs 表示清單。"""
    return "unbounded" if list_item(t) else "1"


class BaseGenerator(ABC):
    def __init__(self, service: ServiceDefinition):
        self.service = service
        self.pkg = service.service_name.lower().replace(" ", "_").replace("-", "_")
        self.class_name = "".join(w.capitalize() for w in re.split(r"[\s\-]+", service.service_name))
        # 名稱 → 模型的索引，查找 O(1)；重複名稱時沿用第一個
        self.models_by_name = {}
        for model in service.models:
            self.models_by_name.setdefault(model.name, model)

    def _model_refs(self, types) -> list:
        """types 中引用到的模型名稱（含清單元素），已排序且不重複。"""
        return sorted({base_type(t) for t in types} & self.models_by_name.keys())

    @abstractmethod
    def generate(self) -> Dict[str, str]:
        """Returns {file_path: content}"""
        pass

    def _is_primitive(self, t: str) -> bool:
        return t.lower() in PRIMITIVE_TYPES
