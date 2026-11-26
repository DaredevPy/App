import csv
import io
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import AdminContext, get_current_admin
from app.core.exceptions import ApiError
from app.db.session import get_db
from app.schemas.report import SalesReportResponse
from app.services.report import ReportService

router = APIRouter(prefix="/admin/reports", tags=["reports"])


@router.get("/sales", response_model=SalesReportResponse)
def sales_report(
    start_date: date | None = None,
    end_date: date | None = None,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> SalesReportResponse:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ApiError(
            status_code=422,
            code="INVALID_DATE_RANGE",
            message="Intervalo de datas invalido.",
        )
    return ReportService(db).sales_report(start_date, end_date)


@router.get("/sales.csv")
def sales_report_csv(
    start_date: date | None = None,
    end_date: date | None = None,
    context: AdminContext = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> Response:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ApiError(
            status_code=422,
            code="INVALID_DATE_RANGE",
            message="Intervalo de datas invalido.",
        )
    report = ReportService(db).sales_report(start_date, end_date)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["data", "pedidos", "faturamento_centavos"])
    for day in report.by_day:
        writer.writerow(
            [day.date.isoformat(), day.orders_count, day.revenue_cents]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="vendas.csv"'},
    )
