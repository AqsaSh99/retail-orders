import logging
import os 
import smtplib
import ssl 
import sys
from email.message import EmailMessage
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
INPUT_FILE = BASE_DIR / "orders.csv"

SALES_FILE = BASE_DIR / "daily_store_sales.csv"
QUARANTINE_FILE = BASE_DIR /"quarantine.csv"
LOG_FILE = BASE_DIR / "process_orders.log"

REQUIRED_COLUMNS = ["order_id", "updated_at", "store_id", "sku", "qty", "unit_price"]
logger = logging.getLogger("process_orders")

def setup_logging():
    """Send log messages to both the console and the log file."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )

def load_orders(path):
    """Read orders CSV as text and check it has the columns we need."""
    orders = pd.read_csv(path, dtype=str, keep_default_na=False)

    missing = [col for col in REQUIRED_COLUMNS if col not in orders.columns]
    if missing:
        raise ValueError(f"Missing columns: {missing}")
    if orders.empty:    
        raise ValueError("The input file has no orders in it")


    #Removing Stray spaces so a SKU of "  " becomes a true blank
    for col in REQUIRED_COLUMNS:
        orders[col] = orders[col].str.strip()

    return orders

def parse_columns(orders):
    """Add real date and number columns. Values that cannot be read becomes blank."""
    orders = orders.copy()
    orders["updated_at_parsed"] = pd.to_datetime(
        orders["updated_at"], format="%Y-%m-%d %H:%M:%S", errors="coerce"
    )
    orders["qty_parsed"] = pd.to_numeric(orders["qty"], errors="coerce")
    orders["unit_price_parsed"] = pd.to_numeric(orders["unit_price"], errors="coerce")
    return orders

def deduplicate(orders):
    """Keep only the row with the latest updated_at for each order_id."""
    orders = orders.sort_values("updated_at_parsed", na_position="first", kind="stable")
    is_older = orders.duplicated("order_id", keep="last") & (orders["order_id"] != "")
    return orders[~is_older].sort_index()

def split_valid_and_rejected(orders):
    """Split orders into good rows (with revenue) rejected rows (with a reason)."""
    checks = {
        "missing order_id": orders["order_id"] == "",
        "invalid updated_at": orders["updated_at_parsed"].isna(),
        "missing store_id": orders["store_id"] == "",
        "blank sku": orders["sku"] == "",
        "missing or invalid qty": orders["qty_parsed"].isna(),
        "missing or invalid unit_price": orders["unit_price_parsed"].isna(),
        "unit_price not above 0": orders["unit_price_parsed"] <= 0,
    }

    reasons = pd.Series("", index=orders.index)
    for reason, failed in checks.items():
        reasons[failed] = reasons[failed] + reason + "; "
    reasons = reasons.str.removesuffix("; ")

    valid = orders[reasons == ""].copy()
    valid["revenue"] = (valid["qty_parsed"] * valid["unit_price_parsed"]).round(2)

    rejected = orders.loc[reasons != "", REQUIRED_COLUMNS].copy()
    rejected["reject_reason"] = reasons[reasons != ""].copy()
    return valid, rejected

def summarise_by_store_and_day(valid):
    """Add up the valid orders for each store on the day."""
    valid = valid.copy()
    valid["order_date"] = valid["updated_at_parsed"].dt.date
    daily = valid.groupby(["store_id", "order_date"], as_index=False).agg(
        order_count=("order_id", "count"),
        net_qty=("qty_parsed", "sum"),
        revenue=("revenue", "sum"),
    )
    daily["net_qty"] = daily["net_qty"].convert_dtypes()
    daily["revenue"] = daily["revenue"].round(2)
    return daily

def send_email(subject, body):
    """Send a plain text email using the settings in the .env file."""
    try:
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = os.environ["EMAIL_FROM"]
        message["To"] = os.environ["EMAIL_TO"]
        message.set_content(body)

        host = os.environ["SMTP_HOST"]
        port = int(os.environ["SMTP_PORT"])
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
            server.send_message(message)
        logger.info("Email sent: %s",subject)
    except Exception:
        logger.exception("Could not send email: %s", subject)


def run():
    """Run every step in order and log what happened."""
    logger.info("Run started")

    orders = load_orders(INPUT_FILE)
    logger.info("Loaded %d rows from %s", len(orders), INPUT_FILE.name)

    orders = parse_columns(orders)
    latest = deduplicate(orders)
    removed = orders.loc[~orders.index.isin(latest.index), "order_id"]
    logger.info("Removed %d older duplicate rows: %s", len(removed), ", ".join(removed))

    valid, rejected = split_valid_and_rejected(latest)
    logger.info("Valid orders: %d", len(valid))
    if len(rejected) > 0:
        logger.warning("Rejected orders: %d", len(rejected))
        for reason, count in rejected["reject_reason"].value_counts().items():
            logger.warning(" %s: %d", reason, count)

    daily = summarise_by_store_and_day(valid)
    daily.to_csv(SALES_FILE, index=False)
    logger.info("Saved %d rows to %s", len(daily), SALES_FILE.name)
    rejected.to_csv(QUARANTINE_FILE, index=False)
    logger.info("Saved %d rows to %s", len(rejected), QUARANTINE_FILE.name)

    logger.info("Total revenue: %.2f", valid["revenue"].sum())
    logger.info("Run finished successfully")


    return (
        f"Rows loaded: {len(orders)}\n"
        f"Older duplicates removed: {len(removed)}\n"
        f"Valid orders: {len(valid)}\n"
        f"Rejected orders: {len(rejected)}\n"
        f"Total revenue: {valid['revenue'].sum():.2f}\n"
    )

if __name__=="__main__":
    setup_logging()
    load_dotenv(BASE_DIR / ".env")
    try:
        summary = run()
    except Exception as error:
        logger.exception("Run failed")
        send_email("Retail orders: run FAILED", f"The run failed with this error:\n\n{error}")
        sys.exit(1)
    send_email("Retail orders: run successful", summary)


    




