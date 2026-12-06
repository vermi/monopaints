"""Create and update the Stripe side of the shop from data/shop.json.

Usage:
  python3 tools/stripe_shop.py plan             # show what setup would create; needs no key
  python3 tools/stripe_shop.py setup [--live]   # create products, prices, shipping rates, buy links
  python3 tools/stripe_shop.py sync [--live]    # mark paid-for paintings as sold in data/shop.json

Each painting that is "available" with "checkout": true gets one Stripe
payment link that accepts a single payment, so an original cannot sell
twice. The links are saved to data/stripe-live.json (or stripe-test.json
without --live); tools/build_shop.py reads that file for the buy buttons.

Without --live the script only accepts a test-mode key, and with --live
only a live key. The key comes from the STRIPE_API_KEY environment
variable, or from the macOS Keychain item "monopaints-stripe-test" or
"monopaints-stripe-live". A restricted key is enough: write access to
Products, Prices, Shipping rates and Payment Links, and read access to
Checkout Sessions.

Uses only the Python standard library.
"""

import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SHOP_JSON = os.path.join(ROOT, "data", "shop.json")
API = "https://api.stripe.com/v1"


# ---------- files ----------

def load_shop():
    with open(SHOP_JSON, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, value):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write("\n")


def state_path(live):
    return os.path.join(ROOT, "data", "stripe-live.json" if live else "stripe-test.json")


def load_state(live):
    path = state_path(live)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"mode": "live" if live else "test", "shipping_rates": {}, "works": {}}


# ---------- Stripe ----------

def load_key(live):
    key = os.environ.get("STRIPE_API_KEY", "").strip()
    if not key:
        service = "monopaints-stripe-live" if live else "monopaints-stripe-test"
        found = subprocess.run(["security", "find-generic-password", "-s", service, "-w"],
                               capture_output=True, text=True)
        key = found.stdout.strip() if found.returncode == 0 else ""
        if not key:
            sys.exit(f"No Stripe key. Set STRIPE_API_KEY or add a Keychain item named {service}.")
    key_is_live = "_live_" in key
    if key_is_live and not live:
        sys.exit("This is a live key. Run again with --live if you mean to change the real shop.")
    if live and not key_is_live:
        sys.exit("--live needs a live key, and this one is a test key.")
    return key


def flatten(value, prefix=""):
    """Stripe's form encoding: {"a": {"b": [1]}} becomes a[b][0]=1."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from flatten(inner, f"{prefix}[{name}]" if prefix else name)
    elif isinstance(value, (list, tuple)):
        for index, inner in enumerate(value):
            yield from flatten(inner, f"{prefix}[{index}]")
    elif isinstance(value, bool):
        yield prefix, "true" if value else "false"
    else:
        yield prefix, str(value)


class Stripe:
    def __init__(self, key):
        self.key = key

    def call(self, method, path, params=None, missing_ok=False):
        url = API + path
        body = None
        if params:
            encoded = urllib.parse.urlencode(list(flatten(params)))
            if method == "GET":
                url += "?" + encoded
            else:
                body = encoded.encode()
        request = urllib.request.Request(url, data=body, method=method)
        request.add_header("Authorization", "Bearer " + self.key)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404 and missing_ok:
                return None
            try:
                message = json.load(error)["error"]["message"]
            except Exception:
                message = error.reason
            sys.exit(f"Stripe refused {method} {path} ({error.code}): {message}")


# ---------- what the shop should have ----------

def size_key(work):
    return f"{work['height_in']}x{work['width_in']}"


def for_checkout(data):
    return [w for w in data["works"] if w["status"] == "available" and w.get("checkout", True)]


def product_id(work):
    return "painting_" + work["slug"].replace("-", "_")


def product_fields(data, work):
    settings = data["settings"]
    series = next((s["title"] for s in data["series"] if s["id"] == work.get("series")), "")
    from_series = f" From the series {series}." if series else ""
    deep = ""
    if work.get("depth_in"):
        # Plain text for Stripe: "1 1/2" becomes "1-1/2".
        deep = f", {work['depth_in'].replace(' ', '-')} in deep"
        if work.get("profile"):
            deep += f" ({work['profile'].lower()} profile)"
    return {
        "name": work["title"],
        "description": f"Original oil painting on canvas, {work['height_in']} x {work['width_in']} in{deep}, "
                       f"{work['year']}.{from_series} One of a kind.",
        "images": [f"{settings['site']}/assets/works/{work['slug']}-1600.jpg"],
        "url": f"{settings['site']}/shop/{work['slug']}/",
        "type": "good",
        "shippable": True,
        "active": True,
        "metadata": {"slug": work["slug"]},
    }


def missing_rates(data):
    rates = data["settings"]["shipping"]["rates_usd"]
    needed = sorted({size_key(w) for w in for_checkout(data)})
    return [size for size in needed if rates.get(size) is None]


# ---------- commands ----------

def plan(data):
    settings = data["settings"]
    rates = settings["shipping"]["rates_usd"]
    works = for_checkout(data)
    print(f"{len(works)} paintings would get a buy link "
          f"(ships to: {', '.join(settings['shipping']['countries'])}; "
          f"Stripe Tax: {'on' if settings.get('stripe_tax') else 'off'}).\n")
    for work in works:
        rate = rates.get(size_key(work))
        shipping = "NOT SET" if rate is None else ("free" if rate == 0 else f"${rate:,}")
        print(f"  {work['title']:<20} ${work['price_usd']:>6,}   shipping {shipping:<8} {product_id(work)}")
    skipped = [w for w in data["works"] if w not in works]
    for work in skipped:
        reason = work["status"] if work["status"] != "available" else "email only"
        print(f"  {work['title']:<20} no buy link ({reason})")
    missing = missing_rates(data)
    if missing:
        print(f"\nSet a shipping price in data/shop.json for: {', '.join(missing)} (0 means free shipping).")


def ensure_rate(stripe, data, state, size):
    """Shipping rate id for a canvas size, or None when shipping is free."""
    settings = data["settings"]["shipping"]
    cents = int(round(settings["rates_usd"][size] * 100))
    label = settings["label"]
    current = state["shipping_rates"].get(size)
    if cents == 0:
        if current:
            stripe.call("POST", f"/shipping_rates/{current['id']}", {"active": False})
            del state["shipping_rates"][size]
        return None
    if current and current["amount"] == cents and current["label"] == label:
        return current["id"]
    created = stripe.call("POST", "/shipping_rates", {
        "display_name": label,
        "type": "fixed_amount",
        "fixed_amount": {"amount": cents, "currency": "usd"},
        "tax_behavior": "exclusive",
        "metadata": {"size": size},
    })
    if current:
        stripe.call("POST", f"/shipping_rates/{current['id']}", {"active": False})
    state["shipping_rates"][size] = {"id": created["id"], "amount": cents, "label": label}
    print(f"  shipping rate for {size}: ${cents / 100:,.2f}")
    return created["id"]


def ensure_product(stripe, data, work):
    pid = product_id(work)
    fields = product_fields(data, work)
    if stripe.call("GET", f"/products/{pid}", missing_ok=True) is None:
        stripe.call("POST", "/products", {"id": pid, **fields})
    else:
        stripe.call("POST", f"/products/{pid}", fields)
    return pid


def ensure_price(stripe, work, pid):
    cents = work["price_usd"] * 100
    lookup = f"{pid}_{cents}"
    found = stripe.call("GET", "/prices", {"lookup_keys": [lookup], "active": True, "limit": 1})
    if found["data"]:
        return found["data"][0]["id"]
    created = stripe.call("POST", "/prices", {
        "product": pid,
        "currency": "usd",
        "unit_amount": cents,
        "lookup_key": lookup,
        "tax_behavior": "exclusive",
    })
    return created["id"]


def paid_count(stripe, link):
    """How many times a payment link has been paid."""
    count = (link.get("restrictions") or {}).get("completed_sessions", {}).get("count")
    if count is not None:
        return count
    sessions = stripe.call("GET", "/checkout/sessions",
                           {"payment_link": link["id"], "status": "complete", "limit": 1})
    return len(sessions["data"])


def ensure_link(stripe, data, state, work, price_id, rate_id):
    settings = data["settings"]
    slug = work["slug"]
    wanted = {
        "price": price_id,
        "shipping_rate": rate_id,
        "countries": settings["shipping"]["countries"],
        "tax": bool(settings.get("stripe_tax")),
    }
    current = state["works"].get(slug)
    if current:
        remote = stripe.call("GET", f"/payment_links/{current['link_id']}", missing_ok=True)
        if remote and paid_count(stripe, remote) >= 1:
            print(f"  {work['title']}: already paid for. Run sync to mark it sold. No new link made.")
            return
        unchanged = all(current.get(name) == value for name, value in wanted.items())
        if remote and remote["active"] and unchanged:
            print(f"  {work['title']}: link is up to date")
            return
    params = {
        "line_items": [{"price": price_id, "quantity": 1}],
        "restrictions": {"completed_sessions": {"limit": 1}},
        "shipping_address_collection": {"allowed_countries": wanted["countries"]},
        "after_completion": {"type": "redirect", "redirect": {"url": settings["site"] + "/shop/thanks/"}},
        "inactive_message": "This painting has sold.",
        "automatic_tax": {"enabled": wanted["tax"]},
        "payment_intent_data": {"description": f"{work['title']} (original painting)"},
        "metadata": {"slug": slug},
    }
    if rate_id:
        params["shipping_options"] = [{"shipping_rate": rate_id}]
    created = stripe.call("POST", "/payment_links", params)
    if current:
        stripe.call("POST", f"/payment_links/{current['link_id']}", {"active": False})
    state["works"][slug] = {"link_id": created["id"], "url": created["url"],
                            "amount": work["price_usd"] * 100, **wanted}
    print(f"  {work['title']}: {created['url']}")


def setup(data, live):
    missing = missing_rates(data)
    if missing:
        sys.exit(f"Set a shipping price in data/shop.json for: {', '.join(missing)} (0 means free shipping).")
    stripe = Stripe(load_key(live))
    state = load_state(live)
    path = state_path(live)
    works = for_checkout(data)
    print(f"{'LIVE' if live else 'Test'} mode, {len(works)} paintings.")

    rates = {}
    for size in sorted({size_key(w) for w in works}):
        rates[size] = ensure_rate(stripe, data, state, size)
        save_json(path, state)

    for work in works:
        pid = ensure_product(stripe, data, work)
        price_id = ensure_price(stripe, work, pid)
        rate_id = rates[size_key(work)]
        ensure_link(stripe, data, state, work, price_id, rate_id)
        save_json(path, state)

    # Turn off links for paintings that are no longer sold through checkout.
    keep = {w["slug"] for w in works}
    sold = {w["slug"] for w in data["works"] if w["status"] == "sold"}
    for slug in [s for s in state["works"] if s not in keep and s not in sold]:
        stripe.call("POST", f"/payment_links/{state['works'][slug]['link_id']}", {"active": False})
        del state["works"][slug]
        save_json(path, state)
        print(f"  {slug}: link turned off")

    build = "python3 tools/build_shop.py" + ("" if live else " --test")
    print(f"\nSaved {os.path.relpath(path, ROOT)}. Next: {build}")


def sync(data, live):
    stripe = Stripe(load_key(live))
    state = load_state(live)
    by_slug = {w["slug"]: w for w in data["works"]}
    changed = []
    for slug, record in state["works"].items():
        work = by_slug.get(slug)
        if not work or work["status"] != "available":
            continue
        link = stripe.call("GET", f"/payment_links/{record['link_id']}", missing_ok=True)
        if link and paid_count(stripe, link) >= 1:
            work["status"] = "sold"
            changed.append(work["title"])
    if not changed:
        print("Nothing new has sold.")
        return
    if live:
        save_json(SHOP_JSON, data)
        print(f"Marked sold: {', '.join(changed)}. Next: python3 tools/build_shop.py, then commit and push.")
    else:
        print(f"Paid for in test mode (data/shop.json left alone): {', '.join(changed)}.")


def main():
    parser = argparse.ArgumentParser(description="Create and update the Stripe side of the shop.")
    parser.add_argument("command", choices=["plan", "setup", "sync"])
    parser.add_argument("--live", action="store_true", help="work on the real shop instead of test mode")
    args = parser.parse_args()
    data = load_shop()
    if args.command == "plan":
        plan(data)
    elif args.command == "setup":
        setup(data, args.live)
    else:
        sync(data, args.live)


if __name__ == "__main__":
    main()
