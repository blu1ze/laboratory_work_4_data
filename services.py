"""Steps 2-3: two different DB mechanisms that protect the balance.

A) "update":     conditional UPDATE ... WHERE balance >= price (one atomic statement).
B) "for_update": SELECT ... FOR UPDATE (pessimistic row lock), then check in Python.

create_order() picks the mechanism from env ORDER_MECHANISM (default: "update"),
so both can be measured with the same unchanged stands.
"""
import os
from sqlalchemy import select, update
from models import User, Product, Order

class OutOfStockError(Exception): pass
class InsufficientFundsError(Exception): pass

def _load(session, user_id, product_id, lock_user=False):
    user = session.get(User, user_id, with_for_update=lock_user)
    if user is None:
        raise LookupError("Пользователь не найден")
    product = session.get(Product, product_id)
    if product is None:
        raise LookupError("Товар не найден")
    if product.stock <= 0:
        raise OutOfStockError("Товара нет в наличии")
    return user, product

def create_order_update(session, user_id, product_id):
    """Mechanism A: check and debit in ONE conditional UPDATE."""
    with session.begin():
        user, product = _load(session, user_id, product_id)
        price = product.price
        debited = session.execute(
            update(User)
            .where(User.id == user_id, User.balance >= price)
            .values(balance=User.balance - price)
        ).rowcount
        if debited == 0:
            raise InsufficientFundsError("Недостаточно средств")
        product.stock -= 1  # still unprotected: fixed in step 4
        session.add(Order(user_id=user_id, product_id=product_id, amount=price))

def create_order_for_update(session, user_id, product_id):
    """Mechanism B: lock the user row first, then check and debit as usual."""
    with session.begin():
        # FOR UPDATE: a competing transaction waits here until we commit/rollback,
        # then re-reads the row and sees the NEW balance.
        user, product = _load(session, user_id, product_id, lock_user=True)
        price = product.price
        if user.balance < price:
            raise InsufficientFundsError("Недостаточно средств")
        user.balance -= price
        product.stock -= 1  # still unprotected: fixed in step 4
        session.add(Order(user_id=user_id, product_id=product_id, amount=price))

_MECHANISMS = {"update": create_order_update, "for_update": create_order_for_update}

def create_order(session, user_id, product_id):
    return _MECHANISMS[os.environ.get("ORDER_MECHANISM", "update")](session, user_id, product_id)
