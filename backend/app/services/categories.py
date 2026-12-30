"""Deterministic, type-aware suggestions; explicit user choices always win."""
import unicodedata
from sqlalchemy import select
from fastapi import HTTPException
from app.models import Category, Transaction, CustomCategory

# Specific multi-word phrases carry more weight than individual words.
# Word boundaries prevent false matches such as "uber" inside "tuber".
EXPENSE_RULES = {
    "Food & Groceries": (
        "food", "grocery", "groceries", "supermarket", "vegetables", "fruits", "milk", "restaurant",
        "lunch", "dinner", "breakfast", "snack", "snacks", "coffee", "tea", "pizza", "biryani",
        "swiggy", "zomato", "starbucks", "dominos", "kfc", "blinkit", "zepto", "bigbasket", "big basket", "dmart", "d mart", "kirana", "ration",
        "साब्जी", "सब्जी", "किराना", "खाना",
    ),
    "Rent": ("rent", "house rent", "flat rent", "apartment rent", "lease payment", "pg rent", "hostel rent", "किराया"),
    "Transportation": ("uber", "ola", "rapido", "cab", "taxi", "auto rickshaw", "rickshaw", "metro", "bus fare", "bus ticket",
                       "petrol", "diesel", "fuel", "parking", "toll", "fastag", "commute", "vehicle service"),
    "Shopping": ("shopping", "amazon", "flipkart", "myntra", "ajio", "meesho", "clothing", "clothes", "shirt", "shoes",
                 "jeans", "electronics", "laptop", "mobile phone", "handbag", "furniture"),
    "Entertainment": ("movie", "cinema", "theatre", "theater", "netflix", "spotify", "hotstar", "bookmyshow", "concert",
                      "amazon prime", "prime video", "gaming", "game subscription", "pvr", "inox"),
    "Healthcare": ("doctor", "hospital", "clinic", "medicine", "medicines", "medical", "pharmacy", "apollo", "dentist",
                   "dental", "health checkup", "lab test", "prescription", "therapy", "दवा"),
    "Education": ("school", "college", "university", "tuition", "course", "books", "textbook", "exam fee", "school fee",
                  "college fee", "udemy", "coursera", "coaching", "stationery"),
    "Bills & Utilities": ("electricity", "electricity bill", "water bill", "utility", "utilities", "internet", "broadband",
                          "wifi", "wi fi", "gas bill", "lpg", "mobile recharge", "phone bill", "recharge", "airtel", "jio",
                          "bsnl", "maintenance bill", "बिजली"),
    "Travel": ("flight", "airline", "airfare", "hotel", "vacation", "holiday", "travel", "irctc", "train", "train ticket",
               "railway ticket", "makemytrip", "make my trip", "goibibo", "indigo", "air india", "resort"),
    "Personal Care": ("salon", "barber", "haircut", "spa", "skincare", "skin care", "cosmetics", "makeup", "shampoo",
                      "toiletries", "grooming", "pedicure", "manicure", "gym", "fitness"),
}
INCOME_RULES = {
    "Monthly Salary": ("salary", "payroll", "monthly salary", "wages", "salary credit", "paycheck", "stipend"),
    "Freelancing": ("freelance", "freelancing", "freelancer", "client project", "upwork", "fiverr", "contract work",
                    "consulting fee", "freelance payment"),
    "Business Income": ("business", "business income", "sales", "customer payment", "shop revenue", "invoice payment",
                        "commission", "revenue"),
    "Investments": ("dividend", "interest", "fd interest", "fixed deposit interest", "investment return", "capital gains",
                    "mutual fund redemption", "bond interest"),
    "Cashback": ("cashback", "cash back", "reward credit", "cashback received"),
}


def normalize(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    # Keep Unicode combining marks (including Hindi vowel signs).
    return " ".join("".join(c if unicodedata.category(c)[0] in {"L", "N", "M"} else " " for c in folded).split())


def suggest_category_name(description: str, kind: str) -> tuple[str, bool]:
    rules, fallback = (INCOME_RULES, "Other Income") if kind == "income" else (EXPENSE_RULES, "Other")
    normalized = " " + normalize(description) + " "
    scores = {}
    for category, keywords in rules.items():
        # Prefer specificity over overlapping broad keywords, e.g. Prime Video
        # rather than Amazon Shopping. Don't double-count words in a phrase.
        matches = [len(normalize(k).split()) ** 2 for k in keywords if " " + normalize(k) + " " in normalized]
        if matches:
            scores[category] = max(matches)
    if not scores:
        return fallback, False
    highest = max(scores.values())
    winners = [category for category, score in scores.items() if score == highest]
    if len(winners) != 1:
        return fallback, False
    return winners[0], True


def suggest_category(db, description: str, kind: str, user_id: int | None = None):
    # Learn from this user's most recent exact normalized descriptions only.
    # Explicit edits naturally correct future suggestions. No cross-user training.
    if user_id is not None:
        key = normalize(description)
        if key:
            history = db.scalars(select(Transaction)
                .where(Transaction.user_id == user_id, Transaction.type == kind)
                .order_by(Transaction.updated_at.desc(), Transaction.id.desc()).limit(300)).all()
            for row in history:
                if normalize(row.description) == key:
                    category = resolve_category(db, row, user_id)
                    if category.type == kind:
                        return category, True
    name, matched = suggest_category_name(description, kind)
    category = db.scalar(select(Category).where(Category.name == name, Category.type == kind))
    if category is None:
        raise HTTPException(503, "Category definitions are not available.")
    return category, matched


def public_category_id(category):
    # Custom IDs are negative in API contracts, so the two tables' IDs cannot
    # collide. Legacy deployments see only standard fallback categories.
    return -category.id if isinstance(category, CustomCategory) else category.id


def resolve_category(db, row, user_id):
    if row.custom_category_id is not None:
        custom = db.get(CustomCategory, row.custom_category_id)
        if custom and custom.user_id == user_id:
            return custom
    return db.get(Category, row.category_id) if row.category_id is not None else None


def lookup_category(db, value, user_id):
    if value is None:
        return None
    if value < 0:
        category = db.get(CustomCategory, -value)
        return category if category and category.user_id == user_id else None
    return db.get(Category, value)
