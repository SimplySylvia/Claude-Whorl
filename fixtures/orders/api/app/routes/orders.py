"""What the web can ask about orders."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.models import Customer, Order
from app.store import Session
from app.tasks import charge

router = APIRouter(prefix="/orders")


@router.get("/")
async def list_orders(session: Session):
    found = []
    for order in await session.scalars(select(Order)):
        customer = await session.get(Customer, order.customer_id)  # WH015
        found.append({"id": order.id, "customer": customer.name})
    return found


@router.get("/named")
async def list_named(session: Session):
    orders = list(await session.scalars(select(Order)))
    asked = {order.customer_id for order in orders}
    names = {one.id: one.name for one in await session.scalars(select(Customer).where(Customer.id.in_(asked)))}
    return [{"id": order.id, "customer": names[order.customer_id]} for order in orders]


@router.get("/{number}")
async def read_order(number: int, session: Session):
    order = await session.get(Order, number)
    if order is None:
        raise HTTPException(404)
    return order


@router.post("/{number}/pay", status_code=202)
async def pay_order(number: int):
    charge.delay(number)
    return {"id": number}
