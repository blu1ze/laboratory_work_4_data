"""Step 2: protect the balance with a conditional UPDATE (balance >= price).

The debit and the funds check are ONE SQL statement, so no other
transaction can slip in between "check" and "write".
"""
from sqlalchemy import select, update
from models import User, Product, Order

class OutOfStockError(Exception): pass
class InsufficientFundsError(Exception): pass

def create_order(session, user_id, product_id):
    with session.begin():
        user = session.get(User, user_id)
        if user is None:
            raise LookupError("Пользователь не найден")
        product = session.get(Product, product_id)
        if product is None:
            raise LookupError("Товар не найден")
        price = product.price
        if product.stock <= 0:
            raise OutOfStockError("Товара нет в наличии")

        # Atomic check-and-debit: PostgreSQL locks the user row, and a waiting
        # transaction re-evaluates "balance >= price" on the NEW committed value.
        debited = session.execute(
            update(User)
            .where(User.id == user_id, User.balance >= price)
            .values(balance=User.balance - price)
        ).rowcount
        if debited == 0:
            raise InsufficientFundsError("Недостаточно средств")

        product.stock -= 1  # still a read-modify-write: fixed in step 4
        session.add(Order(user_id=user_id, product_id=product_id, amount=price))
