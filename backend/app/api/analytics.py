from datetime import date
from fastapi import APIRouter,Response
from app.api.dependencies import DB,CurrentUser
from app.schemas import AnalyticsRead,Insight
from app.services.analytics import analytics
from app.services.reports import csv_report,pdf_report

router=APIRouter()
@router.get("/dashboard",response_model=AnalyticsRead)
@router.get("/analytics",response_model=AnalyticsRead)
def get_analytics(db:DB,user:CurrentUser,start:date|None=None,end:date|None=None):
    return analytics(db,user.id,start,end)

@router.get("/insights",response_model=list[Insight])
def insights(db:DB,user:CurrentUser,start:date|None=None,end:date|None=None):
    return analytics(db,user.id,start,end).insights

@router.get("/reports/csv")
def csv(db:DB,user:CurrentUser,start:date|None=None,end:date|None=None):
    return Response(csv_report(db,user.id,start,end),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=smartspend-report.csv"})

@router.get("/reports/pdf")
def pdf(db:DB,user:CurrentUser,start:date|None=None,end:date|None=None):
    return Response(pdf_report(db,user.id,start,end),media_type="application/pdf",headers={"Content-Disposition":"attachment; filename=smartspend-report.pdf"})
