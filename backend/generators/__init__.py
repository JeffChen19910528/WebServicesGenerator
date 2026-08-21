import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from typing import Dict, List
from models import ServiceDefinition
from generators.base import BaseGenerator

from generators.soap.java_spring import JavaSpringWSGenerator
from generators.soap.java_cxf import JavaCXFGenerator
from generators.soap.python_spyne import PythonSpyneGenerator
from generators.soap.nodejs_soap import NodeJSSoapGenerator
from generators.soap.csharp_wcf import CSharpWCFGenerator
from generators.soap.php_soap import PHPSoapGenerator
from generators.soap.go_soap import GoSoapGenerator

from generators.rest.java_spring_boot import JavaSpringBootGenerator
from generators.rest.python_fastapi import PythonFastAPIGenerator
from generators.rest.python_flask import PythonFlaskGenerator
from generators.rest.python_django import PythonDjangoGenerator
from generators.rest.nodejs_express import NodeJSExpressGenerator
from generators.rest.nodejs_nestjs import NodeJSNestJSGenerator
from generators.rest.nodejs_fastify import NodeJSFastifyGenerator
from generators.rest.csharp_aspnet import CSharpAspNetGenerator
from generators.rest.php_laravel import PHPLaravelGenerator
from generators.rest.php_slim import PHPSlimGenerator
from generators.rest.go_gin import GoGinGenerator
from generators.rest.go_echo import GoEchoGenerator
from generators.rest.ruby_rails import RubyRailsGenerator
from generators.rest.ruby_sinatra import RubySinatraGenerator

# Single source of truth: framework id, display label, category and generator
# class all live together, so adding a framework only requires one edit here
# instead of keeping this list and a separate label list in sync.
FRAMEWORKS = [
    {"id": "soap-java-spring-ws", "label": "Java (Spring-WS)", "category": "soap", "cls": JavaSpringWSGenerator},
    {"id": "soap-java-cxf", "label": "Java (Apache CXF)", "category": "soap", "cls": JavaCXFGenerator},
    {"id": "soap-python-spyne", "label": "Python (spyne)", "category": "soap", "cls": PythonSpyneGenerator},
    {"id": "soap-nodejs-soap", "label": "Node.js (soap)", "category": "soap", "cls": NodeJSSoapGenerator},
    {"id": "soap-csharp-wcf", "label": "C# (CoreWCF)", "category": "soap", "cls": CSharpWCFGenerator},
    {"id": "soap-php", "label": "PHP (SoapServer)", "category": "soap", "cls": PHPSoapGenerator},
    {"id": "soap-go", "label": "Go (gowsdl)", "category": "soap", "cls": GoSoapGenerator},
    {"id": "rest-java-spring-boot", "label": "Java (Spring Boot)", "category": "rest", "cls": JavaSpringBootGenerator},
    {"id": "rest-python-fastapi", "label": "Python (FastAPI)", "category": "rest", "cls": PythonFastAPIGenerator},
    {"id": "rest-python-flask", "label": "Python (Flask)", "category": "rest", "cls": PythonFlaskGenerator},
    {"id": "rest-python-django", "label": "Python (Django REST)", "category": "rest", "cls": PythonDjangoGenerator},
    {"id": "rest-nodejs-express", "label": "Node.js (Express)", "category": "rest", "cls": NodeJSExpressGenerator},
    {"id": "rest-nodejs-nestjs", "label": "Node.js (NestJS)", "category": "rest", "cls": NodeJSNestJSGenerator},
    {"id": "rest-nodejs-fastify", "label": "Node.js (Fastify)", "category": "rest", "cls": NodeJSFastifyGenerator},
    {"id": "rest-csharp-aspnet", "label": "C# (ASP.NET Core)", "category": "rest", "cls": CSharpAspNetGenerator},
    {"id": "rest-php-laravel", "label": "PHP (Laravel)", "category": "rest", "cls": PHPLaravelGenerator},
    {"id": "rest-php-slim", "label": "PHP (Slim)", "category": "rest", "cls": PHPSlimGenerator},
    {"id": "rest-go-gin", "label": "Go (Gin)", "category": "rest", "cls": GoGinGenerator},
    {"id": "rest-go-echo", "label": "Go (Echo)", "category": "rest", "cls": GoEchoGenerator},
    {"id": "rest-ruby-rails", "label": "Ruby (Rails API)", "category": "rest", "cls": RubyRailsGenerator},
    {"id": "rest-ruby-sinatra", "label": "Ruby (Sinatra)", "category": "rest", "cls": RubySinatraGenerator},
]

GENERATORS = {f["id"]: f["cls"] for f in FRAMEWORKS}


def get_generator(framework: str, service: ServiceDefinition) -> BaseGenerator:
    cls = GENERATORS.get(framework)
    if not cls:
        raise ValueError(f"Unknown framework: {framework}")
    return cls(service)


def list_frameworks() -> Dict[str, List[Dict[str, str]]]:
    """Returns {"soap": [{id, label}, ...], "rest": [{id, label}, ...]}"""
    result: Dict[str, List[Dict[str, str]]] = {"soap": [], "rest": []}
    for f in FRAMEWORKS:
        result[f["category"]].append({"id": f["id"], "label": f["label"]})
    return result
