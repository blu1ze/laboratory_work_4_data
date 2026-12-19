"""Step 5 demo: the database itself rejects a negative balance and a negative stock.
Run after: python setup.py && python -m alembic upgrade head
"""
from decimal import Decimal
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from db import SessionLocal
from models import User, Product

def read_state():
    with SessionLocal() as s:
        return s.get(User, 1).balance, s.get(Product, 1).stock

def try_write(label, stmt):
    before = read_state()
    session = SessionLocal()
    try:
        with session.begin():
            session.execute(stmt)
        print(f"{label}: ЗАПИСАНО (ограничения нет!)")
    except IntegrityError as exc:
        # session.begin() has already rolled the transaction back
        print(f"{label}: ОТКАЗ БД -> {exc.orig.diag.constraint_name}")
    finally:
        session.close()
    after = read_state()
    print(f"  до отката: balance={before[0]} stock={before[1]} | после: balance={after[0]} stock={after[1]}"
          f" | данные сохранены: {before == after}")

try_write("balance = -10", update(User).where(User.id == 1).values(balance=Decimal("-10.00")))
try_write("stock = -1", update(Product).where(Product.id == 1).values(stock=-1))
