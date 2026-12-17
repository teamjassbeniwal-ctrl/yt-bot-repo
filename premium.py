import json
import os
from datetime import datetime, timedelta
from neonpay import create_neonpay, PaymentStage, PaymentStatus

DATA_FILE = "premium_users.json"


def load_data():
    if os.path.exists(DATA_FILE):
        return json.load(open(DATA_FILE))
    return {
        "users": {},
        "plans": {
            "basic": {"name": "Basic", "price": 50, "days": 30, "max_duration": 600},
            "pro": {"name": "Pro", "price": 150, "days": 30, "max_duration": 3600},
        },
    }


def save_data(d):
    json.dump(d, open(DATA_FILE, "w"), indent=2)


def is_premium(user_id: int) -> bool:
    d = load_data()
    u = d["users"].get(str(user_id))
    if not u:
        return False
    if u.get("plan") == "lifetime":
        return True
    exp = u.get("expires")
    return exp and datetime.fromisoformat(exp) > datetime.now()


def get_plan(user_id: int) -> str:
    d = load_data()
    u = d["users"].get(str(user_id))
    if not u:
        return "free"
    if u.get("plan") == "lifetime":
        return "lifetime"
    if u.get("expires") and datetime.fromisoformat(u["expires"]) > datetime.now():
        return u.get("plan", "free")
    return "free"


def setup_payments(application):
    # ✅ Core fix: pass Application directly, no keyword arguments
    neonpay = create_neonpay(application)

    d = load_data()
    for pid, p in d["plans"].items():
        stage = PaymentStage(
            title=f"{p['name']} Plan",
            description=f"Premium for {p['days']} days. Max video length: {p['max_duration']}s",
            price=p["price"],
            payload={"plan": pid},
        )
        neonpay.create_payment_stage(pid, stage)

    neonpay.create_payment_stage(
        "lifetime",
        PaymentStage(
            title="Lifetime Premium",
            description="One-time payment, permanent access",
            price=500,
            payload={"plan": "lifetime"},
        ),
    )

    @neonpay.on_payment
    async def on_pay(result):
        if result.status != PaymentStatus.COMPLETED:
            return
        d = load_data()
        uid = str(result.user_id)
        plan = result.metadata.get("plan", "basic")
        if plan == "lifetime":
            d["users"][uid] = {"plan": "lifetime", "expires": None}
        else:
            days = d["plans"][plan]["days"]
            d["users"][uid] = {
                "plan": plan,
                "expires": (datetime.now() + timedelta(days=days)).isoformat(),
            }
        save_data(d)
        await application.bot.send_message(
            result.user_id, f"✅ {plan} premium activated!"
        )

    return neonpay
