# Processing of Retail Orders

A Python script that not only cleans daily retail file, seperates the data that is invalid but also creates a summary od the sales by store and the day. Each steps is bing logged and the result of every rn is received by an email.

## What it does (Steps it takes when runs each time)

1. Loads the csv file, "orders.csv' while keeping leading zeros in SKU codes.
2. Converts dates and numbers, and flags values that cannot be read.
3. Keeps only the latest version of each order, based on `updated_at`.
4. Moves invalid orders to `quarantine.csv` with a `reject_reason`.
5. Calculates revenue (`qty * unit_price`) for valid orders.
6. Saves store and day totals to `daily_store_sales.csv`.
7. Sends a success email with a summary, or a failure email with the error message.

## Setup

You need Python and an email account that can send through SMTP. The project was built and tested with Python 3.14 on Windows.

**1. Clone the repository and open the folder**

```
git clone https://github.com/AqsaSh99/retail-orders.git
cd retail-orders
```

**2. Create a virtual environment and install the packages**

Windows:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Mac or Linux:

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**3. Add your email settings**

Make a copy of `.env.example`, name it `.env`, and fill in your own details:

| Setting | Meaning |
|---|---|
| `SMTP_HOST` | Email server, for example `smtp.gmail.com` |
| `SMTP_PORT` | Server port, `587` for Gmail |
| `SMTP_USER` | Account used to sign in |
| `SMTP_PASSWORD` | Password or app password |
| `EMAIL_FROM` | Address the email is sent from |
| `EMAIL_TO` | Address that receives the email |

Gmail needs an app password instead of your normal password. Turn on 2-Step Verification, then create one at https://myaccount.google.com/apppasswords.

The `.env` file is in `.gitignore`, so your password is not uploaded.

## Run it

Windows:

```
.venv\Scripts\python process_orders.py
```

Mac or Linux:

```
.venv/bin/python process_orders.py
```

To process another file, replace `orders.csv` with a file that has the same columns: `order_id`, `updated_at`, `store_id`, `sku`, `qty` and `unit_price`.

## Output

| File | Contents |
|---|---|
| `daily_store_sales.csv` | Order count, net quantity and revenue for each store and day |
| `quarantine.csv` | Rejected orders and the reason for each one |
| `process_orders.log` | A record of every run |

With the sample file, you should see 52 rows loaded, 4 older duplicates removed, 41 valid orders, 7 rejected orders and total revenue of 2148.13.

## Assumptions

- Duplicates are removed before validation, so only the latest version of an order is checked.
- Older duplicates are not put in `quarantine.csv`. Their order IDs are written to the log.
- A negative `qty` is a customer return. It is kept, and it reduces quantity and revenue.
- The file has no separate order date, so the day comes from `updated_at`.

## If something goes wrong

- If the run fails, the error is logged and emailed, and the script ends with exit code 1.
- If the email cannot be sent, the error is logged and any CSV files already created are kept.

## Copyright

© 2026 AQSA SHEIKH. All rights reserved.
This project was created for a particular task. Please do not reuse it without permission.
