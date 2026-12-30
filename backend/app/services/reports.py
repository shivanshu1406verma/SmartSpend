import csv,io
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4,landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,LongTable
from app.services.analytics import analytics
from app.services.transactions import transaction_query, transaction_read
from app.models import Transaction

def rows(db,uid,start,end):
    statement=transaction_query(uid,start=start,end=end).order_by(Transaction.transaction_date,Transaction.id)
    for row in db.scalars(statement).yield_per(500):
        yield transaction_read(db,row)

def csv_cell(v):
    s=str(v or "")
    if s.lstrip().startswith(("=","+","-","@")) or s.startswith(("\t","\r","\n")): return "'"+s
    return s

def csv_report(db,uid,start,end):
    a=analytics(db,uid,start,end)
    output=io.StringIO()
    writer=csv.writer(output)
    writer.writerow(["SmartSpend report",a.start,a.end])
    writer.writerow(["Income (INR)",a.income,"Expenses (INR)",a.expenses,"Net (INR)",a.balance])
    writer.writerow(["Savings rate (%)",round(a.savings_rate,2),"Average daily spending (INR)",a.avg_daily_spending])
    writer.writerow([])
    writer.writerow(["Expense category","Amount (INR)"])
    for c in a.categories: writer.writerow([c.name,c.amount])
    writer.writerow([])
    writer.writerow(["Date","Type","Description","Category","Payment method","Amount (INR)","Notes"])
    for r in rows(db,uid,a.start,a.end):
        writer.writerow([r.transaction_date,r.type,csv_cell(r.description),r.category,r.payment_method,r.amount,csv_cell(r.notes)])
    return output.getvalue().encode("utf-8-sig")

def pdf_report(db,uid,start,end):
    a=analytics(db,uid,start,end)
    buffer=io.BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=landscape(A4),rightMargin=30,leftMargin=30,topMargin=32,bottomMargin=32)
    styles=getSampleStyleSheet()
    def p(s): return Paragraph(escape(str(s or "")),styles["BodyText"])
    story=[Paragraph("SmartSpend | Financial report",styles["Title"]),p(f"{a.start} to {a.end} | Currency: INR"),Spacer(1,12),
           p(f"Income: INR {a.income:,.2f} | Expenses: INR {a.expenses:,.2f} | Net: INR {a.balance:,.2f} | Savings rate: {a.savings_rate:.1f}%"),p(f"Average daily spending: INR {a.avg_daily_spending:,.2f}"),Spacer(1,12)]
    def table(data,widths):
        t=LongTable(data,colWidths=widths,repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#daf4e5")),("TEXTCOLOR",(0,0),(-1,0),colors.HexColor("#122336")),("VALIGN",(0,0),(-1,-1),"TOP"),("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#f4f7f8")]),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
        return t
    if a.categories:
        story += [Paragraph("Expense breakdown",styles["Heading2"]),table([["Category","Amount (INR)"]]+[[p(c.name),str(c.amount)] for c in a.categories],[250,130]),Spacer(1,12)]
    if a.budgets:
        story += [Paragraph("Budget performance",styles["Heading2"]),table([["Budget","Limit (INR)","Spent (INR)","Used"]]+[[p(b.category),str(b.amount),str(b.spent),f"{b.percentage:.1f}%"] for b in a.budgets],[230,100,100,80]),Spacer(1,12)]
    story += [Paragraph("Transactions",styles["Heading2"])]
    data=[["Date","Type","Description","Category","Payment","Amount (INR)","Notes"]]
    for r in rows(db,uid,a.start,a.end):
        data.append([str(r.transaction_date),r.type,p(r.description),p(r.category),p(r.payment_method),str(r.amount),p(r.notes)])
    story.append(table(data,[75,55,150,100,85,90,220]))
    doc.build(story)
    return buffer.getvalue()
