from fastapi import APIRouter, Depends, Response

from app.controllers import report_controller
from app.controllers.dependencies import require_parent
from app.schemas.report_schema import GenerateReportRequest, ReportListResponse, SendReportResponse

router = APIRouter(prefix="/api/reports", tags=["Progress reports"])


@router.get("", response_model=ReportListResponse)
def list_reports(parent=Depends(require_parent)):
    return report_controller.list_reports(parent)


@router.post("/generate", response_model=SendReportResponse)
def generate_report(data: GenerateReportRequest, parent=Depends(require_parent)):
    return report_controller.generate_and_send(data, parent)


@router.post("/{report_id}/email", response_model=SendReportResponse)
def email_report(report_id: str, parent=Depends(require_parent)):
    return report_controller.email_report(report_id, parent)


@router.get("/{report_id}/pdf")
def download_report(report_id: str, parent=Depends(require_parent)):
    content, file_name = report_controller.get_pdf(report_id, parent)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{file_name}"'},
    )
