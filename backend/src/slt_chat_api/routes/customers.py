"""Customer notes (FR-024 and FR-025). Each customer belongs to one user (ISD-007).

Use made-up customer names in tests and demos (ISD-026).
"""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Chat, Customer, User, utcnow
from ..security import current_user
from .chats import ChatOut, chat_out, own_customer

router = APIRouter(prefix="/api/customers", tags=["customers"])


class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    notes: str = Field(default="", max_length=10000)


class CustomerPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    notes: str | None = Field(default=None, max_length=10000)


class CustomerOut(BaseModel):
    id: int
    name: str
    notes: str
    updated_at: datetime
    chat_count: int = 0


class CustomerDetail(CustomerOut):
    chats: list[ChatOut]


def _out(db: Session, customer: Customer) -> CustomerOut:
    count = len(db.scalars(select(Chat.id).where(Chat.customer_id == customer.id)).all())
    return CustomerOut(
        id=customer.id, name=customer.name, notes=customer.notes, updated_at=customer.updated_at, chat_count=count
    )


@router.get("", response_model=list[CustomerOut])
def list_customers(user: User = Depends(current_user), db: Session = Depends(get_db)):
    customers = db.scalars(select(Customer).where(Customer.user_id == user.id).order_by(Customer.name)).all()
    return [_out(db, c) for c in customers]


@router.post("", response_model=CustomerOut, status_code=201)
def create_customer(body: CustomerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "name_required")
    customer = Customer(user_id=user.id, name=name, notes=body.notes)
    db.add(customer)
    db.commit()
    return _out(db, customer)


@router.get("/{customer_id}", response_model=CustomerDetail)
def get_customer(customer_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    customer = own_customer(db, customer_id, user)
    chats = db.scalars(select(Chat).where(Chat.customer_id == customer.id).order_by(Chat.updated_at.desc())).all()
    return CustomerDetail(**_out(db, customer).model_dump(), chats=[chat_out(db, c) for c in chats])


@router.patch("/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, body: CustomerPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    customer = own_customer(db, customer_id, user)
    if body.name is not None:
        customer.name = body.name.strip()
    if body.notes is not None:
        customer.notes = body.notes
    customer.updated_at = utcnow()
    db.commit()
    return _out(db, customer)


@router.delete("/{customer_id}", status_code=204)
def delete_customer(customer_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """The linked chats stay. They lose the link only."""
    customer = own_customer(db, customer_id, user)
    db.execute(update(Chat).where(Chat.customer_id == customer.id).values(customer_id=None))
    db.delete(customer)
    db.commit()
