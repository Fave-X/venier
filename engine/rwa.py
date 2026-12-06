"""Tokenized RWA / xStocks detection and pure-Python U.S. Eastern market-hours tagger."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any


XSTOCK_SYMBOLS: frozenset[str] = frozenset(
    {
        "AAPLX",
        "ABBVX",
        "ABTX",
        "ACNX",
        "AMZNX",
        "APPX",
        "AVGOX",
        "AZNX",
        "BACX",
        "BRKBX",
        "COINX",
        "CRCLX",
        "CRMX",
        "CRWDX",
        "CSCOX",
        "CVXX",
        "DHRX",
        "GLDX",
        "GMEX",
        "GOOGLX",
        "GSX",
        "HDX",
        "HONX",
        "HOODX",
        "IBMX",
        "INTCX",
        "JNJX",
        "JPMX",
        "KOX",
        "LINX",
        "LLYX",
        "MAX",
        "MCDX",
        "MDTX",
        "METAX",
        "MRKX",
        "MSFTX",
        "MSTRX",
        "NFLXX",
        "NVDAX",
        "NVOX",
        "ORCLX",
        "PEPX",
        "PFEX",
        "PGX",
        "PLTRX",
        "PMX",
        "QQQX",
        "SPYX",
        "TMOX",
        "TQQQX",
        "TSLAX",
        "UNHX",
        "VX",
        "VTI X".replace(" ", ""),
        "WMTX",
        "XOMX",
    }
)

# Canonical Solana mainnet mints for major Ondo & Backed/xStocks RWA tokens
KNOWN_RWA_MINTS: dict[str, tuple[str, str]] = {
    # Ondo yield-bearing / RWA tokens on Solana
    "A1KLoBrKBde8Ty9qtNQUtq3C2ortoC3u7twggz7sEto6": ("Ondo", "tokenized_treasury"),
    # xStocks canonical mints (Backed Finance)
    "Xsc9qvGR1efVDFGLrVsmkzv3qi45LTBjeUKSPmx9qEh": ("xStocks", "tokenized_equity"),   # NVDAx
    "XsDoVfqeBukxuZHWhdvWHBhgEHjGNst4MLodqsJHzoB": ("xStocks", "tokenized_equity"),   # TSLAx
    "XsoCS1TfEyfFhfvj8EtZ528L3CaKBDBRqRapnBbDF2W": ("xStocks", "tokenized_etf"),       # SPYx
    "XsbEhLAtcf6HdfpFZ5xEMdqW8nfAvcsP5bdudRLJzJp": ("xStocks", "tokenized_equity"),   # AAPLx
    "Xs3eBt7uRfJX8QUs4suhyU8p2M6DoUDrJyWBa8LLZsg": ("xStocks", "tokenized_equity"),   # AMZNx
    "XspzcW1PRtgf6Wj92HCiZdjzKCyFekVD8P5Ueh3dRMX": ("xStocks", "tokenized_equity"),   # MSFTx
    "Xsa62P5mvPszXL1krVUnU5ar38bBSVcWAB6fmPCo5Zu": ("xStocks", "tokenized_equity"),   # METAx
    "XsCPL9dNWBMvFtTmwcCA5v3xWPSMEBCszbQdiLLq6aN": ("xStocks", "tokenized_equity"),   # GOOGLx
    "Xs7ZdzSHLU9ftNJsii5fCeJhoRWSC32SQGzGQtePxNu": ("xStocks", "tokenized_equity"),   # COINx
    "XsP7xzNPvEHS1m6qfanPUGjNmdnmsLKEoNAnHjdxxyZ": ("xStocks", "tokenized_equity"),   # MSTRx
    "Xs8S1uUs1zvS2p7iwtsG3b6fkhpvmwz4GYU3gWAmWHZ": ("xStocks", "tokenized_etf"),       # QQQx
    "XsvNBAYkrDRNhA7wPHQfX3ZUXZyZLdnCQDfHZ56bzpg": ("xStocks", "tokenized_equity"),   # HOODx
    "XsueG8BtpquVJX9LVLLEGuViXUungE6WmK5YZ3p3bd1": ("xStocks", "tokenized_equity"),   # CRCLx
    "Xsv9hRk1z5ystj9MhnA7Lq4vjSsLwzL2nxrwmwtD3re": ("xStocks", "tokenized_commodity"), # GLDx
}

ONDO_SYMBOLS: frozenset[str] = frozenset({"USDY", "OUSG"})


def _nth_sunday_day(year: int, month: int, nth: int) -> int:
    first_day = datetime(year, month, 1, tzinfo=timezone.utc)
    # Python weekday(): Monday=0 .. Sunday=6
    first_sunday = 1 + (6 - first_day.weekday()) % 7
    return first_sunday + (nth - 1) * 7


def us_eastern_offset_hours(utc_dt: datetime) -> int:
    """Return U.S. Eastern UTC offset (-4 EDT or -5 EST) using pure stdlib DST rules."""
    if utc_dt.tzinfo is None:
        utc_dt = utc_dt.replace(tzinfo=timezone.utc)
    else:
        utc_dt = utc_dt.astimezone(timezone.utc)

    year = utc_dt.year
    dst_start = datetime(
        year, 3, _nth_sunday_day(year, 3, 2), 7, 0, 0, tzinfo=timezone.utc
    )
    dst_end = datetime(
        year, 11, _nth_sunday_day(year, 11, 1), 6, 0, 0, tzinfo=timezone.utc
    )
    return -4 if dst_start <= utc_dt < dst_end else -5


def classify_us_market_session(utc_epoch: int | float | None) -> dict[str, Any]:
    """Classify a UTC epoch timestamp against U.S. NYSE/Nasdaq regular hours."""
    if utc_epoch is None:
        return {
            "session": "UNKNOWN",
            "eastern_time_iso": None,
            "tz_abbr": None,
        }

    utc_dt = datetime.fromtimestamp(float(utc_epoch), tz=timezone.utc)
    offset_hours = us_eastern_offset_hours(utc_dt)
    tz_abbr = "EDT" if offset_hours == -4 else "EST"
    et_tz = timezone(timedelta(hours=offset_hours), name=tz_abbr)
    et_dt = utc_dt.astimezone(et_tz)

    if et_dt.weekday() >= 5:
        session = "WEEKEND"
    else:
        hhmm = (et_dt.hour, et_dt.minute)
        if (9, 30) <= hhmm < (16, 0):
            session = "US_MARKET_HOURS"
        else:
            session = "US_OFF_HOURS"

    return {
        "session": session,
        "eastern_time_iso": et_dt.isoformat(),
        "tz_abbr": tz_abbr,
    }


def is_tokenized_rwa_token(
    mint: str,
    symbol: str | None = None,
    name: str | None = None,
    categories: list[str] | None = None,
) -> dict[str, Any]:
    """Identify whether a Solana token is a tokenized equity, ETF, or RWA."""
    clean_mint = (mint or "").strip()
    if clean_mint in KNOWN_RWA_MINTS:
        provider, asset_class = KNOWN_RWA_MINTS[clean_mint]
        return {
            "is_rwa": True,
            "rwa_provider": provider,
            "asset_class": asset_class,
        }

    sym_upper = (symbol or "").strip().upper()
    name_lower = (name or "").strip().lower()
    cats_lower = " ".join(str(c).lower() for c in (categories or []))

    if sym_upper in XSTOCK_SYMBOLS or "xstock" in name_lower or "xstocks" in cats_lower:
        asset_class = "tokenized_etf" if sym_upper in {"SPYX", "QQQX", "TQQQX", "VTIX"} else "tokenized_equity"
        return {
            "is_rwa": True,
            "rwa_provider": "xStocks",
            "asset_class": asset_class,
        }

    if sym_upper in ONDO_SYMBOLS or "ondo" in name_lower or "ondo" in cats_lower:
        return {
            "is_rwa": True,
            "rwa_provider": "Ondo",
            "asset_class": "tokenized_equity" if "stock" in name_lower or "etf" in name_lower else "tokenized_rwa",
        }

    rwa_keywords = ("tokenized stock", "tokenized equity", "tokenized etf", "real world asset")
    if any(kw in name_lower or kw in cats_lower for kw in rwa_keywords):
        return {
            "is_rwa": True,
            "rwa_provider": "RWA",
            "asset_class": "tokenized_rwa",
        }

    return {
        "is_rwa": False,
        "rwa_provider": None,
        "asset_class": "crypto",
    }
