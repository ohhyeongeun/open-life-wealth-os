#!/usr/bin/env python3
"""Read-only local sync template for Toss Securities Open API -> local snapshot JSON.

Security & safety guarantees:
- Strict read-only: only allows OAuth2 token issuance (POST /oauth2/token) and
  allowlisted GET requests for account/holding reads. Any order/buy/sell/cancel/
  modify/transfer endpoint or non-GET request is hard-blocked in code.
- Credentials are loaded ONLY from a local `.env` file (never committed).
- Account numbers, secrets, and tokens are never logged or written to the output file.
- All other existing entries in your local snapshot JSON file are preserved untouched;
  Toss data is merged solely under
  the dedicated `tossSecurities` key.
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_ENV_PATH = REPO_ROOT / ".env"
DEFAULT_SNAPSHOT_PATH = REPO_ROOT / "data" / "snapshot.local.json"
DEFAULT_BASE_URL = "https://openapi.tossinvest.com"

# Strict read-only endpoint paths. Verify exact paths against the official
# Toss Securities Open API docs (https://developers.tossinvest.com/docs) before live use.
TOKEN_PATH = "/oauth2/token"
ALLOWED_GET_PATHS = {
    "/api/v1/accounts",
    "/api/v1/accounts/balances",
    "/api/v1/accounts/holdings",
}

FORBIDDEN_KEYWORDS = (
    "order",
    "buy",
    "sell",
    "cancel",
    "modify",
    "amend",
    "withdraw",
    "transfer",
    "deposit",
    "conditional",
)


def parse_dotenv_only(env_path: pathlib.Path) -> dict[str, str]:
    """Parse key=value pairs directly from `.env` only (ignores process environment)."""
    if not env_path.exists():
        raise FileNotFoundError(
            f".env file not found at {env_path}. "
            "Copy .env.example to .env and fill in your Toss Securities Open API credentials."
        )
    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        values[key] = val
    return values


def _assert_read_only_request(method: str, path: str) -> None:
    """Hard guardrail preventing any non-read-only API call."""
    method_upper = method.upper()
    lower_path = path.lower()

    if any(kw in lower_path for kw in FORBIDDEN_KEYWORDS):
        raise RuntimeError(f"Blocked forbidden trading/mutation endpoint: {method_upper} {path}")

    if method_upper == "POST" and path == TOKEN_PATH:
        return

    if method_upper == "GET" and path in ALLOWED_GET_PATHS:
        return

    raise RuntimeError(
        f"Blocked non-allowlisted request: {method_upper} {path}. "
        "This script is strictly read-only."
    )


def _http_json(
    method: str,
    base_url: str,
    path: str,
    *,
    headers: dict[str, str] | None = None,
    form_data: dict[str, str] | None = None,
    query: dict[str, str] | None = None,
    timeout: int = 15,
) -> Any:
    _assert_read_only_request(method, path)

    url = base_url.rstrip("/") + path
    if query:
        url = f"{url}?{urllib.parse.urlencode(query)}"

    req_headers = {"Accept": "application/json", **(headers or {})}
    body: bytes | None = None
    if form_data is not None:
        req_headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urllib.parse.urlencode(form_data).encode("utf-8")

    req = urllib.request.Request(url, data=body, headers=req_headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Toss API HTTP {exc.code} on {method.upper()} {path}: {err_body}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error on {method.upper()} {path}: {exc.reason}") from exc


def fetch_access_token(base_url: str, client_id: str, client_secret: str) -> str:
    """Issue a short-lived OAuth2 access token via client_credentials."""
    payload = _http_json(
        "POST",
        base_url,
        TOKEN_PATH,
        form_data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        },
    )
    token = payload.get("access_token") if isinstance(payload, dict) else None
    if not token:
        raise RuntimeError("OAuth2 response did not include access_token.")
    return str(token)


def fetch_toss_holdings(base_url: str, access_token: str) -> list[dict[str, Any]]:
    """Fetch and sanitize holdings across Toss Securities accounts (read-only)."""
    auth_headers = {"Authorization": f"Bearer {access_token}"}

    accounts_resp = _http_json("GET", base_url, "/api/v1/accounts", headers=auth_headers)
    accounts = _extract_items(accounts_resp, ("accounts", "data", "items"))

    sanitized_holdings: list[dict[str, Any]] = []
    for account in accounts:
        account_ref = (
            account.get("accountKey")
            or account.get("accountNo")
            or account.get("account_id")
            or account.get("id")
        )
        if not account_ref:
            continue

        acct_headers = {**auth_headers, "X-Tossinvest-Account": str(account_ref)}
        account_type = str(account.get("accountType") or account.get("type") or "toss")

        holdings_resp = _http_json(
            "GET", base_url, "/api/v1/accounts/holdings", headers=acct_headers
        )
        items = _extract_items(holdings_resp, ("holdings", "positions", "data", "items"))
        for item in items:
            sanitized_holdings.append(_sanitize_holding(item, account_type))

    return sanitized_holdings


def _extract_items(payload: Any, candidate_keys: tuple[str, ...]) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if isinstance(payload, dict):
        for key in candidate_keys:
            value = payload.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
            if isinstance(value, dict):
                for inner_key in candidate_keys:
                    inner_val = value.get(inner_key)
                    if isinstance(inner_val, list):
                        return [x for x in inner_val if isinstance(inner_val, dict)]
    return []


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _sanitize_holding(item: dict[str, Any], account_type: str) -> dict[str, Any]:
    """Strip account identifiers and keep only sanitized portfolio fields."""
    symbol = str(item.get("symbol") or item.get("ticker") or item.get("stockCode") or "").strip()
    name = str(item.get("name") or item.get("stockName") or symbol).strip()
    currency = str(item.get("currency") or "KRW").upper()
    quantity = _to_float(item.get("quantity") or item.get("qty") or item.get("shares"))
    avg_price = _to_float(item.get("avgPrice") or item.get("averagePrice"))
    current_price = _to_float(item.get("currentPrice") or item.get("price"))
    market_value = _to_float(
        item.get("marketValue") or item.get("evalAmount") or (quantity * current_price)
    )
    unrealized_pnl = _to_float(item.get("unrealizedPnl") or item.get("profitLoss"))

    return {
        "accountType": account_type,
        "symbol": symbol,
        "name": name,
        "currency": currency,
        "quantity": round(quantity, 6),
        "avgPrice": round(avg_price, 4),
        "currentPrice": round(current_price, 4),
        "marketValue": round(market_value, 2),
        "unrealizedPnl": round(unrealized_pnl, 2),
    }


def merge_into_snapshot(
    snapshot: dict[str, Any],
    holdings: list[dict[str, Any]],
    synced_at: str,
) -> dict[str, Any]:
    """Merge sanitized Toss holdings into snapshot without touching existing entries.

    Preserves all other portfolio and off-app records completely untouched.
    """
    merged = copy.deepcopy(snapshot)

    totals_by_currency: dict[str, float] = {}
    for row in holdings:
        ccy = row.get("currency", "KRW")
        totals_by_currency[ccy] = round(
            totals_by_currency.get(ccy, 0.0) + _to_float(row.get("marketValue")), 2
        )

    merged["tossSecurities"] = {
        "source": "toss-securities-open-api-readonly",
        "readOnly": True,
        "syncedAt": synced_at,
        "holdingCount": len(holdings),
        "totalsByCurrency": totals_by_currency,
        "holdings": holdings,
        "note": "Account numbers and credentials excluded. Existing snapshot entries preserved untouched.",
    }

    meta = merged.setdefault("meta", {})
    if isinstance(meta, dict):
        meta["tossSyncedAt"] = synced_at

    return merged


def update_google_sheet(
    sheet_id: str,
    credentials_path: str,
    holdings: list[dict[str, Any]],
    synced_at: str,
) -> None:
    """Optional: write sanitized Toss holdings to a dedicated `Toss_Holdings` tab."""
    if not sheet_id or not credentials_path:
        raise RuntimeError(
            "GOOGLE_SHEET_ID and GOOGLE_APPLICATION_CREDENTIALS must be set in .env to use --update-sheet."
        )
    cred_file = pathlib.Path(credentials_path).expanduser()
    if not cred_file.exists():
        raise FileNotFoundError(f"Google credentials file not found: {cred_file}")

    try:
        import gspread  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Optional dependency 'gspread' is not installed. Run: pip install gspread google-auth"
        ) from exc

    client = gspread.service_account(filename=str(cred_file))
    workbook = client.open_by_key(sheet_id)
    tab_name = "Toss_Holdings"
    try:
        ws = workbook.worksheet(tab_name)
    except gspread.WorksheetNotFound:
        ws = workbook.add_worksheet(title=tab_name, rows=max(50, len(holdings) + 10), cols=10)

    header = [
        "syncedAt",
        "accountType",
        "symbol",
        "name",
        "currency",
        "quantity",
        "avgPrice",
        "currentPrice",
        "marketValue",
        "unrealizedPnl",
    ]
    rows = [header] + [
        [
            synced_at,
            h["accountType"],
            h["symbol"],
            h["name"],
            h["currency"],
            h["quantity"],
            h["avgPrice"],
            h["currentPrice"],
            h["marketValue"],
            h["unrealizedPnl"],
        ]
        for h in holdings
    ]
    ws.clear()
    ws.update(range_name="A1", values=rows)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only local sync for Toss Securities Open API into a local snapshot JSON file."
    )
    parser.add_argument(
        "--env-file",
        type=pathlib.Path,
        default=DEFAULT_ENV_PATH,
        help="Path to local .env file (default: repo root .env)",
    )
    parser.add_argument(
        "--snapshot",
        type=pathlib.Path,
        default=DEFAULT_SNAPSHOT_PATH,
        help="Path to local snapshot JSON (default: data/snapshot.local.json)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and preview merged result without writing the snapshot file or Google Sheets.",
    )
    parser.add_argument(
        "--update-sheet",
        action="store_true",
        help="Also update the dedicated Toss_Holdings tab in Google Sheets (requires .env config).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)

    env = parse_dotenv_only(args.env_file)
    client_id = env.get("TOSS_CLIENT_ID", "").strip()
    client_secret = env.get("TOSS_CLIENT_SECRET", "").strip()
    base_url = env.get("TOSS_API_BASE_URL", "").strip() or DEFAULT_BASE_URL
    sheet_id = env.get("GOOGLE_SHEET_ID", "").strip()
    credentials_path = env.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()

    if not client_id or not client_secret:
        print(
            "Error: TOSS_CLIENT_ID and TOSS_CLIENT_SECRET must be set in .env.",
            file=sys.stderr,
        )
        return 1

    if not args.snapshot.exists():
        print(f"Error: snapshot file not found at {args.snapshot}", file=sys.stderr)
        return 1

    snapshot = json.loads(args.snapshot.read_text(encoding="utf-8"))

    token = fetch_access_token(base_url, client_id, client_secret)
    holdings = fetch_toss_holdings(base_url, token)

    kst = dt.timezone(dt.timedelta(hours=9))
    synced_at = dt.datetime.now(tz=kst).strftime("%Y-%m-%d %H:%M:%S KST")
    merged = merge_into_snapshot(snapshot, holdings, synced_at)

    toss_section = merged["tossSecurities"]
    if args.dry_run:
        print("[DRY RUN] Read-only sync succeeded. No files were modified.")
        print(json.dumps(toss_section, ensure_ascii=False, indent=2))
        if args.update_sheet:
            print("[DRY RUN] Skipping Google Sheets update (--update-sheet ignored in dry-run).")
        return 0

    args.snapshot.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Updated {args.snapshot} with {toss_section['holdingCount']} Toss holding(s) "
        f"at {synced_at}. Existing snapshot entries preserved untouched."
    )

    if args.update_sheet:
        update_google_sheet(sheet_id, credentials_path, holdings, synced_at)
        print("Updated Google Sheet worksheet 'Toss_Holdings'.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
