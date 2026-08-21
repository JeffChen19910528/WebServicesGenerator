import io
import zipfile

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from models import GenerateRequest, GenerateTestsRequest
from generators import get_generator, list_frameworks
from test_generators.soap_xml import generate_soap_xml
from test_generators.soapui_project import generate_soapui_project
from test_generators.postman_collection import generate_postman_collection

router = APIRouter(prefix="/api", tags=["generate"])


def _zip_response(files: dict, filename: str) -> StreamingResponse:
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path, content in files.items():
            zf.writestr(file_path, content)
    zip_buffer.seek(0)
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/frameworks")
def get_frameworks():
    return list_frameworks()


@router.post("/generate")
def generate_project(request: GenerateRequest):
    try:
        generator = get_generator(request.framework, request.service)
        files = generator.generate()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Generation error: {str(e)}")

    filename = f"{request.service.service_name}_{request.framework}.zip"
    return _zip_response(files, filename)


@router.post("/generate-tests")
def generate_tests(request: GenerateTestsRequest):
    files = {}

    if "soap-xml" in request.test_types:
        files.update(generate_soap_xml(request.service))
    if "soapui" in request.test_types:
        files.update(generate_soapui_project(request.service))
    if "postman" in request.test_types:
        files.update(generate_postman_collection(request.service))

    if not files:
        raise HTTPException(status_code=400, detail="No test types selected")

    filename = f"{request.service.service_name}_tests.zip"
    return _zip_response(files, filename)
