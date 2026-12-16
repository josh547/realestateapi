"""RealEstateAPI address lookup tester.

Type an address, pick which RealEstateAPI endpoints to call, and see every
result side by side. The API key stays on this machine: the browser talks to
this small Flask server, and the server adds the key when it calls the API.

Run:
    pip install -r requirements.txt
    copy .env.example .env      (then paste your key into .env)
    python app.py
    open http://127.0.0.1:5000
"""

import os
import re
import time

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()

API_BASE = os.environ.get("REALESTATEAPI_BASE", "https://api.realestateapi.com").rstrip("/")
API_KEY = os.environ.get("REALESTATEAPI_KEY", "").strip()

app = Flask(__name__)
app.json.sort_keys = False  # keep tabs in the order the calls ran

# Each endpoint the page can call. "body" builds the JSON request from the
# address the user typed (and the property id, once Property Detail found one).
ENDPOINTS = {
    "autocomplete": {
        "label": "AutoComplete",
        "path": "/v2/AutoComplete",
        "note": "Address suggestions. Free and unlimited.",
        "default": False,
        "body": lambda a, pid: {"search": a, "search_types": ["A"]},
    },
    "detail": {
        "label": "Property Detail",
        "path": "/v2/PropertyDetail",
        "note": "Owner, tax, sale, mortgage, building and lot data for one property.",
        "default": True,
        "body": lambda a, pid: {"address": a, "comps": False, "prior_owner": True},
    },
    "comps": {
        "label": "Comps (v3)",
        "path": "/v3/PropertyComps",
        "note": "Comparable recent sales and a value estimate.",
        "default": True,
        "body": lambda a, pid: {"id": pid} if pid else {"address": a},
    },
    "avm": {
        "label": "AVM (value estimate)",
        "path": "/v2/PropertyAvm",
        "note": "Automated valuation. May not be on every plan.",
        "default": False,
        "body": lambda a, pid: {"address": a},
    },
    "parcel": {
        "label": "Parcel boundary",
        "path": "/v1/PropertyParcel",
        "note": "Parcel boundary as GeoJSON, drawn on a map.",
        "default": False,
        "body": lambda a, pid: {"id": pid} if pid else {"address": a},
    },
    "liens": {
        "label": "Involuntary liens",
        "path": "/v2/Reports/PropertyLiens",
        "note": "Tax and other involuntary liens. Usually needs the property id.",
        "default": False,
        "body": lambda a, pid: {"id": pid} if pid else {"address": a},
    },
    "skiptrace": {
        "label": "Skip trace (owner contact)",
        "path": "/v1/SkipTrace",
        "note": "Owner phones and emails. Costs more credits per call.",
        "default": False,
        "body": lambda a, pid: {"address": a},
    },
}


# Street types the API may only recognise in one spelling.
STREET_WORDS = {
    "tpke": "Turnpike", "tpk": "Turnpike", "pkwy": "Parkway", "hwy": "Highway",
    "expy": "Expressway", "blvd": "Boulevard", "ave": "Avenue", "av": "Avenue",
    "st": "Street", "rd": "Road", "dr": "Drive", "ln": "Lane", "ct": "Court",
    "pl": "Place", "ter": "Terrace", "cir": "Circle", "hl": "Hill",
}
ADDRESS_RE = re.compile(
    r"^\s*(?P<house>\d+[A-Za-z\-]*)\s+(?P<street>[^,]+?)\s*,\s*(?P<city>[^,]+?)\s*,?\s*"
    r"(?P<state>[A-Za-z]{2})\.?\s*(?P<zip>\d{5})?(?:-\d{4})?\s*$"
)


def tidy(address):
    """Fix common typing slips: double spaces, a zip glued to the next word."""
    address = re.sub(r"(\d{5})(?=[A-Za-z])", r"\1 ", address)
    address = re.sub(r"\s+", " ", address).strip()
    return address


def split_address(address):
    """'2352 Hempstead Tpke, East Meadow, NY 11554' -> house/street/city/state/zip."""
    m = ADDRESS_RE.match(address)
    if not m:
        return None
    parts = {k: v.strip() for k, v in m.groupdict().items() if v}
    parts["state"] = parts["state"].upper()
    return parts


def spell_out(street):
    words = street.split()
    out = [STREET_WORDS.get(w.lower().rstrip("."), w) for w in words]
    return " ".join(out)


def detail_attempts(address, picked):
    """The request bodies to try for Property Detail, best first, without repeats."""
    tries = []
    if picked:
        if picked.get("id"):
            tries.append(("suggestion id", {"id": picked["id"]}))
        fields = {k: picked[k] for k in ("house", "street", "city", "state", "zip", "unit") if picked.get(k)}
        if fields.get("house") and fields.get("street"):
            tries.append(("suggestion fields", fields))
    tries.append(("full address", {"address": address}))
    parts = split_address(address)
    if parts:
        tries.append(("split fields", dict(parts)))
        spelled = spell_out(parts["street"])
        if spelled != parts["street"]:
            tries.append(("street type spelled out", {**parts, "street": spelled}))
            tries.append(("full address, spelled out",
                          {"address": f"{parts['house']} {spelled}, {parts['city']}, {parts['state']} {parts.get('zip', '')}".strip()}))
    seen, unique = set(), []
    for label, body in tries:
        key = repr(sorted(body.items()))
        if key not in seen:
            seen.add(key)
            unique.append((label, body))
    return unique


def found_property(result):
    data = (result.get("response") or {}).get("data") if result.get("ok") else None
    return bool(data) and isinstance(data, dict)


def call_api(path, body):
    """POST to RealEstateAPI and return a dict the page can show."""
    url = API_BASE + path
    started = time.time()
    try:
        resp = requests.post(
            url,
            json=body,
            headers={
                "x-api-key": API_KEY,
                "x-user-id": "address-lookup-tester",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=60,
        )
        try:
            data = resp.json()
        except ValueError:
            data = {"raw_text": resp.text[:5000]}
        return {
            "ok": resp.ok,
            "status": resp.status_code,
            "ms": int((time.time() - started) * 1000),
            "url": url,
            "request": body,
            "response": data,
        }
    except requests.RequestException as exc:
        return {
            "ok": False,
            "status": None,
            "ms": int((time.time() - started) * 1000),
            "url": url,
            "request": body,
            "response": {"error": str(exc)},
        }


@app.get("/")
def index():
    endpoints = [
        {"key": k, "label": v["label"], "path": v["path"], "note": v["note"], "default": v["default"]}
        for k, v in ENDPOINTS.items()
    ]
    return render_template("index.html", endpoints=endpoints, has_key=bool(API_KEY), api_base=API_BASE)


@app.post("/api/autocomplete")
def autocomplete():
    """Live suggestions while typing (AutoComplete is free)."""
    search = (request.json or {}).get("search", "").strip()
    if len(search) < 3:
        return jsonify({"data": []})
    search = tidy(search)
    result = call_api("/v2/AutoComplete", {"search": search, "search_types": ["A"]})
    if result["ok"] and not (result["response"] or {}).get("data"):
        result = call_api("/v2/AutoComplete", {"search": search})
    return jsonify(result["response"] if result["ok"] else {"data": [], "error": result["response"]})


@app.post("/api/lookup")
def lookup():
    """Run the chosen endpoints for one address."""
    if not API_KEY:
        return jsonify({"error": "No API key. Put REALESTATEAPI_KEY=... in the .env file and restart."}), 400

    payload = request.json or {}
    address = tidy(payload.get("address") or "")
    picked = payload.get("picked") or None
    chosen = [k for k in payload.get("endpoints", []) if k in ENDPOINTS]
    if not address:
        return jsonify({"error": "Type an address first."}), 400

    results = {}
    property_id = payload.get("id")

    # Property Detail goes first so later calls (comps, liens) can use its id.
    order = sorted(chosen, key=lambda k: 0 if k == "detail" else 1)
    for key in order:
        ep = ENDPOINTS[key]
        if key == "detail":
            # Try several ways of describing the address until one finds the property.
            attempts = []
            for label, body in detail_attempts(address, picked):
                result = call_api(ep["path"], body)
                attempts.append({"how": label, "request": body, "status": result["status"],
                                 "found": found_property(result)})
                if found_property(result):
                    break
            result["attempts"] = attempts
            if not found_property(result):
                result["ok"] = False
        else:
            result = call_api(ep["path"], ep["body"](address, property_id))
        result["label"] = ep["label"]
        result["path"] = ep["path"]
        results[key] = result
        if key == "detail" and found_property(result):
            property_id = property_id or result["response"]["data"].get("id")

    return jsonify({"address": address, "property_id": property_id, "results": results})


@app.post("/api/custom")
def custom():
    """Call any endpoint path with any JSON body, for trying things the presets don't cover."""
    if not API_KEY:
        return jsonify({"error": "No API key set."}), 400
    payload = request.json or {}
    path = "/" + (payload.get("path") or "").strip().lstrip("/")
    if path == "/" or "://" in path or ".." in path:
        return jsonify({"error": "Give a path like /v2/PropertyDetail"}), 400
    result = call_api(path, payload.get("body") or {})
    result["label"] = path
    result["path"] = path
    return jsonify(result)


if __name__ == "__main__":
    if not API_KEY:
        print("WARNING: REALESTATEAPI_KEY is not set. Copy .env.example to .env and add your key.")
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
