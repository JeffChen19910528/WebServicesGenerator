import hashlib
import json
import logging

from fastapi import APIRouter, HTTPException, Response

from archive import build_zip, zip_cache, zip_response
from concurrency import run_cpu
from models import GenerateRequest, GenerateTestsRequest
from generators import get_generator, list_frameworks
from test_generators.soap_xml import generate_soap_xml
from test_generators.soapui_project import generate_soapui_project
from test_generators.postman_collection import generate_postman_collection

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["generate"])

# 框架清單在執行期間不會變動，啟動時序列化一次即可
_FRAMEWORKS_JSON = json.dumps(list_frameworks(), ensure_ascii=False).encode("utf-8")


@router.get("/frameworks")
async def get_frameworks():
    return Response(_FRAMEWORKS_JSON, media_type="application/json")


@router.post("/generate")
async def generate_project(request: GenerateRequest):
    key = hashlib.sha256(request.model_dump_json().encode("utf-8")).hexdigest()

    def build() -> bytes:
        # 排隊期間可能已有相同請求完成，get_or_create 會再查一次快取
        return zip_cache.get_or_create(
            key, lambda: build_zip(get_generator(request.framework, request.service).generate())
        )

    try:
        data = zip_cache.get(key) or await run_cpu(build)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Generation failed (framework=%s)", request.framework)
        raise HTTPException(status_code=500, detail="Generation error，詳細原因請查看後端日誌")

    return zip_response(data, f"{request.service.service_name}_{request.framework}.zip")


@router.post("/generate-tests")
async def generate_tests(request: GenerateTestsRequest):
    try:
        data = await run_cpu(lambda: _build_test_zip(request))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return zip_response(data, f"{request.service.service_name}_tests.zip")


def _build_test_zip(request: GenerateTestsRequest) -> bytes:
    files = {}

    if "soap-xml" in request.test_types:
        files.update(generate_soap_xml(request.service))
    if "soapui" in request.test_types:
        files.update(generate_soapui_project(request.service))
    if "postman" in request.test_types:
        files.update(generate_postman_collection(request.service))

    if not files:
        raise ValueError("No test types selected")
    return build_zip(files)
