import hmac, json, secrets, time, os
from unittest.mock import patch


def check(t, c):
    key = secrets.token_hex(32)
    prefix = "/api/v1/billing/"
    with (
        patch.dict(os.environ, STRIPE_TEST_WEBHOOK=key, CAREER_TEST_INR_PAISE="9900"),
        patch("api.billing.stripe") as provider,
    ):
        provider.return_value = dict(
            id="sample", url="https://checkout.stripe.com/test", livemode=False
        )
        t.assertEqual(c.get(prefix + "practice-export").status_code, 402)
        order = c.post(prefix + "checkout").json()["order"]
        event = dict(
            id="evt",
            type="checkout.session.completed",
            livemode=False,
            data=dict(
                object=dict(
                    metadata=dict(order=order),
                    id="sample",
                    currency="inr",
                    payment_status="paid",
                    amount_total=9900,
                    payment_intent="intent",
                )
            ),
        )

        def send(secret):
            stamp = str(int(time.time()))
            data = json.dumps(event).encode()
            sig = hmac.digest(
                secret.encode(), stamp.encode() + b"." + data, "sha256"
            ).hex()
            return c.post(
                prefix + "webhook",
                content=data,
                headers={"stripe-signature": f"t={stamp},v1={sig}"},
            )

        t.assertEqual(send("invalid").status_code, 400)
        t.assertEqual(send(key).status_code, 200)
        t.assertTrue(send(key).json()["duplicate"])
        t.assertEqual(c.get(prefix + "practice-export").status_code, 200)
        provider.return_value = dict(status="succeeded")
        t.assertEqual(
            c.post(prefix + "orders/" + order + "/refund").json()["state"], "refunded"
        )
        event["id"] = "late"
        send(key)
        t.assertEqual(c.get(prefix + "practice-export").status_code, 402)
        provider.return_value = dict(
            id="sample2", url="https://checkout.stripe.com/test", livemode=False
        )
        order = c.post(prefix + "checkout").json()["order"]
        t.assertEqual(
            c.post(prefix + "orders/" + order + "/cancel").json()["state"], "cancelled"
        )
