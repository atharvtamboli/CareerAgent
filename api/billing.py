"""One-time sandbox practice pass. Does not gate any existing feature."""

import hashlib, hmac, os, secrets, time
import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ValidationError
from api.workspace import owner, database, plans

router = APIRouter(prefix="/api/v1/billing")


def price():
    value = os.getenv("CAREER_TEST_INR_PAISE", "")
    if not value.isdigit() or not 5000 <= int(value) <= 100000:
        raise HTTPException(503, "Test price disabled")
    return int(value)


def stripe(path, body, key):
    token = os.getenv("STRIPE_TEST_KEY", "")
    if not token.startswith("sk_test_"):
        raise HTTPException(503, "Test checkout disabled")
    try:
        res = httpx.post(
            "https://api.stripe.com/v1/" + path,
            auth=(token, ""),
            headers={"Idempotency-Key": key},
            data=body,
            timeout=8,
        )
        res.raise_for_status()
        return res.json()
    except (ValueError, httpx.HTTPError):
        raise HTTPException(502, "Payment provider unavailable")


@router.post("/checkout")
def checkout(uid=Depends(owner), db=Depends(database)):
    amount = price()
    origin = os.getenv("CAREER_PUBLIC_ORIGIN", "http://localhost:3000")
    if not os.getenv("STRIPE_TEST_WEBHOOK"):
        raise HTTPException(503)
    order = secrets.token_hex(20)
    data = stripe(
        "checkout/sessions",
        {
            "mode": "payment",
            "success_url": origin + "/studio/billing",
            "cancel_url": origin + "/studio/billing",
            "line_items[0][price_data][currency]": "inr",
            "line_items[0][price_data][unit_amount]": str(amount),
            "line_items[0][price_data][product_data][name]": "Practice export test pass",
            "line_items[0][quantity]": "1",
            "metadata[order]": order,
            "payment_intent_data[metadata][order]": order,
        },
        order,
    )
    if data.get("livemode") is not False or not data.get("url", "").startswith(
        "https://checkout.stripe.com/"
    ):
        raise HTTPException(502)
    db.execute(
        "INSERT INTO purchases(id,owner,session,amount,state) VALUES(%s,%s,%s,%s,'pending')",
        (order, uid, data["id"], amount),
    )
    return {"url": data["url"], "order": order}


class Event(BaseModel):
    id: str
    type: str
    livemode: bool
    data: dict


def verify(raw, signature):
    key = os.getenv("STRIPE_TEST_WEBHOOK", "")
    try:
        fields = [part.split("=", 1) for part in signature.split(",")]
        stamp = next(v for k, v in fields if k == "t")
        expected = hmac.new(
            key.encode(), stamp.encode() + b"." + raw, hashlib.sha256
        ).hexdigest()
        if (
            not key
            or abs(time.time() - int(stamp)) > 300
            or not any(
                k == "v1" and hmac.compare_digest(expected, v) for k, v in fields
            )
        ):
            raise ValueError
        event = Event.model_validate_json(raw, strict=True)
        if event.livemode:
            raise ValueError
        return event
    except (StopIteration, ValueError, ValidationError, TypeError):
        raise HTTPException(400, "Invalid event")


@router.post("/webhook")
async def webhook(request: Request, db=Depends(database)):
    event = verify(await request.body(), request.headers.get("stripe-signature", ""))
    obj = event.data.get("object", {})
    order = obj.get("metadata", {}).get("order")
    purchase = db.execute(
        "SELECT * FROM purchases WHERE id=%s FOR UPDATE", (order,)
    ).fetchone()
    if not purchase:
        return {"ignored": True}
    if not db.execute(
        "INSERT INTO billing_events VALUES(%s,%s) ON CONFLICT DO NOTHING RETURNING id",
        (event.id, order),
    ).fetchone():
        return {"duplicate": True}
    if obj.get("currency") != "inr":
        raise HTTPException(400)
    if (
        event.type
        in ("checkout.session.completed", "checkout.session.async_payment_succeeded")
        and obj.get("payment_status") == "paid"
    ):
        if (
            obj.get("id") != purchase["session"]
            or obj.get("amount_total") != purchase["amount"]
            or not obj.get("payment_intent")
        ):
            raise HTTPException(400)
        db.execute(
            "UPDATE purchases SET state='paid',intent=%s WHERE id=%s AND state='pending'",
            (obj["payment_intent"], order),
        )
    elif (
        event.type == "charge.refunded"
        and obj.get("amount_refunded") == purchase["amount"]
    ):
        db.execute(
            "UPDATE purchases SET state='refunded' WHERE id=%s AND (intent IS NULL OR intent=%s)",
            (order, obj["payment_intent"]),
        )
    elif (
        event.type == "checkout.session.expired"
        and obj.get("id") == purchase["session"]
    ):
        db.execute(
            "UPDATE purchases SET state='cancelled' WHERE id=%s AND state='pending'",
            (order,),
        )
    return {"received": True}


@router.post("/orders/{order}/{action}")
def change(order: str, action: str, uid=Depends(owner), db=Depends(database)):
    row = db.execute(
        "SELECT * FROM purchases WHERE id=%s AND owner=%s FOR UPDATE", (order, uid)
    ).fetchone()
    if not row:
        raise HTTPException(404)
    if action == "cancel" and row["state"] == "pending":
        stripe("checkout/sessions/" + row["session"] + "/expire", {}, "cancel-" + order)
        state = "cancelled"
    elif action == "refund" and row["state"] == "paid":
        result = stripe("refunds", {"payment_intent": row["intent"]}, "refund-" + order)
        if result.get("status") not in ("pending", "succeeded"):
            raise HTTPException(502)
        state = "refunded" if result["status"] == "succeeded" else "refunding"
    else:
        raise HTTPException(409)
    db.execute("UPDATE purchases SET state=%s WHERE id=%s", (state, order))
    return {"state": state}


@router.get("/practice-export")
def export(uid=Depends(owner), db=Depends(database)):
    if not db.execute(
        "SELECT 1 FROM purchases WHERE owner=%s AND state='paid'", (uid,)
    ).fetchone():
        raise HTTPException(402, "Test pass required")
    from fastapi.responses import JSONResponse

    return JSONResponse(
        plans(uid, db),
        headers={"Content-Disposition": "attachment; filename=practice.json"},
    )


@router.get("/orders")
def orders(uid=Depends(owner), db=Depends(database)):
    return db.execute(
        "SELECT id,amount,state FROM purchases WHERE owner=%s ORDER BY id", (uid,)
    ).fetchall()
