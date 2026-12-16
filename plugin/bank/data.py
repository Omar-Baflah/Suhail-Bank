"""Validated local CSV storage. The cache is read-only by convention."""

from functools import lru_cache
from pathlib import Path
from threading import RLock

import pandas as pd

from .dates import FIRST, LAST, bounds
from .entities import ALIASES, resolve
from .errors import Invalid, require
from .policy import FX

PLUGIN = Path(__file__).resolve().parents[1]
DATA = PLUGIN / "data" if (PLUGIN / "data").is_dir() else PLUGIN.parent / "data"
COLUMNS = {
    "transactions": [
        "txn_id",
        "customer_id",
        "txn_date",
        "txn_date_hijri",
        "product",
        "channel",
        "merchant_category",
        "region",
        "amount",
        "currency",
        "is_international",
        "status",
        "is_disputed",
        "is_fraud",
    ],
    "complaints": [
        "complaint_id",
        "customer_id",
        "opened_date",
        "closed_date",
        "product",
        "category",
        "channel",
        "region",
        "status",
    ],
    "financing": [
        "contract_id",
        "customer_id",
        "product",
        "region",
        "disbursement_date",
        "principal_sar",
        "outstanding_sar",
        "days_past_due",
        "status",
        "as_of_date",
    ],
}
DATE = {
    "transactions": "txn_date",
    "complaints": "opened_date",
    "financing": "as_of_date",
}
FLAGS = {"is_international", "is_disputed", "is_fraud"}
MONEY = {"amount", "principal_sar", "outstanding_sar"}
NUMERIC = FLAGS | MONEY | {"days_past_due"}
PRODUCTS = {
    "transactions": {"بطاقة ائتمانية", "بطاقة مدى", "بطاقة مسبقة الدفع"},
    "complaints": {
        "بطاقة ائتمانية",
        "بطاقة مدى",
        "تمويل شخصي",
        "تمويل عقاري",
        "حساب جاري",
    },
    "financing": {"تمويل شخصي", "تمويل عقاري", "تمويل سيارات"},
}
CHANNELS = {
    "transactions": {"نقاط البيع", "التجارة الإلكترونية", "صراف آلي"},
    "complaints": {"الفرع", "محالة من ساما", "التطبيق", "مركز الاتصال"},
}
LOCK = RLock()


def categories(name: str) -> dict:
    options = {
        "region": set(ALIASES["region"]),
        "product": PRODUCTS[name],
        "status": set(ALIASES[name + ".status"]),
    }
    if name in CHANNELS:
        options["channel"] = CHANNELS[name]
    for field in ("merchant_category", "currency", "category"):
        if field in COLUMNS[name]:
            options[field] = set(ALIASES[field])
    return options


def validate(name: str, frame: pd.DataFrame) -> pd.DataFrame:
    """Validate before publishing to cache. Parse money exactly in integer minor units."""

    def check(condition):
        require(
            condition,
            "MISSING_REQUIRED_DATA",
            "CSV validation failed. Check schema, dates, identifiers and values.",
        )

    cols = COLUMNS[name]
    check(
        list(frame) == cols and 0 < len(frame) <= 1_000_000 and frame[cols[0]].is_unique
    )
    check(
        not frame.isna().any().any()
        and not frame.drop(columns=["closed_date"], errors="ignore").eq("").any().any()
    )
    for field, choices in categories(name).items():
        if field == "region":
            frame[field] = frame[field].map(
                {key: resolve(field, key) for key in frame[field].unique()}
            )
        check(frame[field].isin(choices).all())
        frame[field] = frame[field].astype("category")
    for col in cols:
        if col.endswith("_date"):
            values = frame.loc[frame[col] != "", col]
            check(values.str.fullmatch(r"\d{4}-\d\d-\d\d").all())
            check(
                pd.to_datetime(values, format="%Y-%m-%d", errors="coerce").notna().all()
                and (values <= LAST).all()
            )
        if col in MONEY:
            check(frame[col].str.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?").all())
            frame[col] = frame[col].map(
                lambda x: (
                    int(x.partition(".")[0]) * 100
                    + int(x.partition(".")[2].ljust(2, "0"))
                )
            )
        if col in FLAGS:
            check(frame[col].isin(["0", "1"]).all())
            frame[col] = frame[col].astype("int8")
    check((frame[DATE[name]] >= FIRST).all())
    if name == "complaints":
        closed = frame.status == "مغلقة"
        check((closed == (frame.closed_date != "")).all())
        check((frame.closed_date[closed] >= frame.opened_date[closed]).all())
    if name == "financing":
        check(
            (frame.as_of_date == LAST).all()
            and frame.days_past_due.str.fullmatch(r"[0-9]{1,6}").all()
        )
        frame["days_past_due"] = frame.days_past_due.astype("int64")
        check((frame.loc[frame.status == "مغلق", "outstanding_sar"] == 0).all())
    if name == "transactions":
        pairs = frame[["txn_date", "txn_date_hijri"]].drop_duplicates()
        check(pairs.txn_date_hijri.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}").all())
        check(
            all(
                bounds("H:" + h)[0] == d
                for d, h in pairs.itertuples(index=False, name=None)
            )
        )
        frame["sar_10000"] = frame.amount * frame.currency.astype(object).map(FX)
    return frame


@lru_cache(maxsize=3)
def _read(name: str, size: int, modified_ns: int) -> pd.DataFrame:
    return validate(
        name,
        pd.read_csv(
            DATA / (name + ".csv"),
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        ),
    )


def load(name: str) -> pd.DataFrame:
    require(
        type(name) is str and name in COLUMNS,
        "INVALID_DATASET",
        "Choose transactions, complaints or financing.",
        list(COLUMNS),
    )
    try:
        with LOCK:
            stamp = (DATA / (name + ".csv")).stat()
            return _read(name, stamp.st_size, stamp.st_mtime_ns)
    except (OSError, ValueError, OverflowError):
        raise Invalid(
            "MISSING_REQUIRED_DATA", "Check packaged CSV files and validation report."
        ) from None
