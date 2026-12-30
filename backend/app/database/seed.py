from sqlalchemy import select
from app.models import Category, PaymentMethod

EXPENSE_CATEGORIES = ["Food & Groceries", "Rent", "Transportation", "Shopping", "Entertainment", "Healthcare", "Education", "Bills & Utilities", "Travel", "Personal Care", "Other"]
INCOME_CATEGORIES = ["Monthly Salary", "Freelancing", "Business Income", "Investments", "Cashback", "Other Income"]
PAYMENT_METHODS = ["UPI", "Cash", "Credit Card", "Debit Card", "Net Banking"]

def seed_reference_data(db):
    for type_, names in [("expense", EXPENSE_CATEGORIES), ("income", INCOME_CATEGORIES)]:
        for name in names:
            if not db.scalar(select(Category).where(Category.name == name)):
                db.add(Category(name=name, type=type_))
    for name in PAYMENT_METHODS:
        if not db.scalar(select(PaymentMethod).where(PaymentMethod.name == name)):
            db.add(PaymentMethod(name=name))
    db.commit()

if __name__ == "__main__":
    from app.database.session import SessionLocal
    with SessionLocal() as db:
        seed_reference_data(db)
