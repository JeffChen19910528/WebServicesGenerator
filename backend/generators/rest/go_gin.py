import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from models import ServiceDefinition, ParameterLocation
from generators.base import BaseGenerator, list_item, base_type
from typing import Dict


GO_TYPE_MAP = {
    "string": "string",
    "int": "int",
    "float": "float64",
    "boolean": "bool",
    "date": "time.Time",
    "datetime": "time.Time",
    "void": "",
}


def _go_type(t: str) -> str:
    item = list_item(t)
    if item:
        return f"[]{_go_type(item)}"
    return GO_TYPE_MAP.get(t.lower(), t)


def _go_default_value(t: str) -> str:
    item = list_item(t)
    if item:
        return f"{_go_type(t)}{{}}"
    lower = t.lower()
    if lower == "string":
        return '"ok"'
    elif lower == "int":
        return "0"
    elif lower == "float":
        return "0.0"
    elif lower == "boolean":
        return "false"
    elif lower in ("date", "datetime"):
        return "time.Now()"
    else:
        return f"{t}{{}}"


def _gin_http_method(http_method: str) -> str:
    return http_method.upper()


def _gin_route_path(path: str) -> str:
    # Convert {param} style to :param style for Gin
    import re
    return re.sub(r"\{(\w+)\}", r":\1", path)


class GoGinGenerator(BaseGenerator):
    def __init__(self, service: ServiceDefinition):
        super().__init__(service)

    def generate(self) -> Dict[str, str]:
        files: Dict[str, str] = {}
        files["go.mod"] = self._go_mod()
        files["main.go"] = self._main_go()
        files[f"handlers/{self.pkg}_handler.go"] = self._handlers_go()
        files[f"models/{self.pkg}_models.go"] = self._models_go()
        files["README.md"] = self._readme()
        return files

    def _go_mod(self) -> str:
        return f"""module github.com/{self.pkg}

go 1.26

require (
	github.com/gin-gonic/gin v1.12.0
	github.com/quic-go/quic-go v0.59.1 // indirect
	golang.org/x/net v0.63.0 // indirect
)
"""

    def _main_go(self) -> str:
        lines = [
            f'package main',
            '',
            'import (',
            f'\t"github.com/{self.pkg}/handlers"',
            '\t"github.com/gin-gonic/gin"',
            ')',
            '',
            'func main() {',
            '\tr := gin.Default()',
            '',
        ]

        for method in self.service.methods:
            gin_method = _gin_http_method(method.http_method)
            route_path = _gin_route_path(method.path)
            lines.append(
                f'\tr.{gin_method}("{route_path}", handlers.{method.name[0].upper() + method.name[1:]}Handler)'
            )

        lines += [
            '',
            '\tr.Run(":8080")',
            '}',
        ]
        return '\n'.join(lines) + '\n'

    def _handler_type(self, t: str) -> str:
        """handlers 套件內的型別名稱；模型需加上 models. 前綴。"""
        item = list_item(t)
        if item:
            return f"[]{self._handler_type(item)}"
        return f"models.{t}" if t in self.models_by_name else _go_type(t)

    def _handler_default(self, t: str) -> str:
        if list_item(t) or t in self.models_by_name:
            return f"{self._handler_type(t)}{{}}"
        return _go_default_value(t)

    def _handlers_go(self) -> str:
        # Go 不允許未使用的匯入，只看 handler 實際用到的型別（header 一律是 string）
        used_types = [m.return_type for m in self.service.methods] + [
            p.type for m in self.service.methods for p in m.parameters
            if p.location != ParameterLocation.HEADER
        ]
        needs_time = any(base_type(t).lower() in ("date", "datetime") for t in used_types)

        lines = [
            f'package handlers',
            '',
            'import (',
            '\t"net/http"',
        ]
        if needs_time:
            lines.append('\t"time"')
        lines += [
            '\t"github.com/gin-gonic/gin"',
            ')',
            '',
        ]

        if self._model_refs(used_types):
            lines.insert(lines.index(')'), f'\t"github.com/{self.pkg}/models"')

        for method in self.service.methods:
            func_name = method.name[0].upper() + method.name[1:]
            lines += [
                f'// {func_name}Handler handles {method.http_method} {method.path}',
            ]
            if method.description:
                lines.append(f'// {method.description}')
            lines += [
                f'func {func_name}Handler(c *gin.Context) {{',
            ]

            # Parse parameters
            for param in method.parameters:
                go_type = self._handler_type(param.type)
                if param.location == ParameterLocation.PATH:
                    if go_type == 'string':
                        lines.append(f'\t{param.name} := c.Param("{param.name}")')
                    else:
                        lines.append(f'\t{param.name}Str := c.Param("{param.name}")')
                        lines.append(f'\t_ = {param.name}Str // parse as needed')
                        lines.append(f'\tvar {param.name} {go_type}')
                elif param.location == ParameterLocation.QUERY:
                    if go_type == 'string':
                        lines.append(f'\t{param.name} := c.Query("{param.name}")')
                    else:
                        lines.append(f'\t{param.name}Str := c.Query("{param.name}")')
                        lines.append(f'\t_ = {param.name}Str // parse as needed')
                        lines.append(f'\tvar {param.name} {go_type}')
                elif param.location == ParameterLocation.BODY:
                    lines.append(f'\tvar {param.name} {go_type if go_type else param.type}')
                    lines.append(f'\tif err := c.ShouldBindJSON(&{param.name}); err != nil {{')
                    lines.append(f'\t\tc.JSON(http.StatusBadRequest, gin.H{{"error": err.Error()}})')
                    lines.append('\t\treturn')
                    lines.append('\t}')
                elif param.location == ParameterLocation.HEADER:
                    lines.append(f'\t{param.name} := c.GetHeader("{param.name}")')

            # Suppress unused variable warnings for non-body params
            for param in method.parameters:
                if param.location != ParameterLocation.BODY:
                    lines.append(f'\t_ = {param.name}')

            # Build response
            if method.return_type.lower() == 'void':
                lines.append(
                    f'\tc.JSON(http.StatusOK, gin.H{{"message": "success", "method": "{method.name}"}})'
                )
            else:
                default_val = self._handler_default(method.return_type)
                lines.append(f'\tresult := {default_val}')
                lines.append(f'\tc.JSON(http.StatusOK, gin.H{{"result": result}})')

            lines += ['}', '']

        return '\n'.join(lines) + '\n'

    def _models_go(self) -> str:
        needs_time = any(
            base_type(field.type).lower() in ('date', 'datetime')
            for model in self.service.models
            for field in model.fields
        )

        lines = [
            'package models',
            '',
        ]
        if needs_time:
            lines += ['import "time"', '']

        if not self.service.models:
            lines.append('// No models defined for this service.')

        for model in self.service.models:
            lines.append(f'// {model.name} represents the {model.name} data model.')
            lines.append(f'type {model.name} struct {{')
            for field in model.fields:
                go_type = _go_type(field.type)
                omitempty = ',omitempty' if not field.required else ''
                lines.append(
                    f'\t{field.name[0].upper() + field.name[1:]} {go_type} `json:"{field.name}{omitempty}"`'
                )
            lines += ['}', '']

        return '\n'.join(lines) + '\n'

    def _readme(self) -> str:
        method_docs = []
        for m in self.service.methods:
            method_docs.append(f'- `{m.http_method} {m.path}` — {m.name}' + (f': {m.description}' if m.description else ''))

        routes_section = '\n'.join(method_docs) if method_docs else '- No routes defined.'

        return f"""# {self.service.service_name}

{self.service.description or 'A REST API built with Go and Gin.'}

**Version:** {self.service.version}

## Requirements

- Go 1.26+

## Getting Started

```bash
go mod tidy
go run main.go
```

The server will start on port **8080**.

## Routes

{routes_section}

## Project Structure

```
.
├── go.mod
├── main.go
├── handlers/
│   └── {self.pkg}_handler.go
└── models/
    └── {self.pkg}_models.go
```
"""
