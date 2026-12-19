"""Steps 2-4: concurrency-safe create_order, two different DB mechanisms.

A) "update":     conditional atomic UPDATEs (balance >= price, stock > 0).
B) "for_update": SELECT ... FOR UPDATE on user and product rows, check in Python.

create_order() picks the mechanism from env ORDER_MECHANISM (default: "update"),
so both can be measured with the same unchanged stands.
Lock order is always: user row -> product row (no deadlocks between buyers).
"""
import os
from sqlalchemy import update
from models import User, Product, Order

class OutOfStockError(Exception): pass
class InsufficientFundsError(Exception): pass

def _load(session, user_id, product_id, lock=False):
    user = session.get(User, user_id, with_for_update=lock)
    if user is None:
        raise LookupError("Пользователь не найден")
    product = session.get(Product, product_id, with_for_update=lock)
    if product is None:
        raise LookupError("Товар не найден")
    return user, product

def create_order_update(session, user_id, product_id):
    """Mechanism A: every check is fused with its write in one UPDATE."""
    with session.begin():
        user, product = _load(session, user_id, product_id)
        price = product.price
        if product.stock <= 0:  # fast path only; the real guard is the UPDATE below
            raise OutOfStockError("Товара нет в наличии")
        debited = session.execute(
            update(User)
            .where(User.id == user_id, User.balance >= price)
            .values(balance=User.balance - price)
        ).rowcount
        if debited == 0:
            raise InsufficientFundsError("Недостаточно средств")
        # Step 4: the last unit goes to exactly one buyer; a failure here
        # rolls the whole transaction back, including the debit above.
        taken = session.execute(
            update(Product)
            .where(Product.id == product_id, Product.stock > 0)
            .values(stock=Product.stock - 1)
        ).rowcount
        if taken == 0:
            raise OutOfStockError("Товара нет в наличии")
        session.add(Order(user_id=user_id, product_id=product_id, amount=price))

def create_order_for_update(session, user_id, product_id):
    """Mechanism B: lock the rows first, then check and write as usual."""
    with session.begin():
        # FOR UPDATE: a competing transaction waits here until we commit/rollback,
        # then re-reads the rows and sees the NEW balance and stock.
        user, product = _load(session, user_id, product_id, lock=True)
        price = product.price
        if product.stock <= 0:
            raise OutOfStockError("Товара нет в наличии")
        if user.balance < price:
            raise InsufficientFundsError("Недостаточно средств")
        user.balance -= price
        product.stock -= 1
        session.add(Order(user_id=user_id, product_id=product_id, amount=price))

_MECHANISMS = {"update": create_order_update, "for_update": create_order_for_update}

def create_order(session, user_id, product_id):
    return _MECHANISMS[os.environ.get("ORDER_MECHANISM", "update")](session, user_id, product_id)
