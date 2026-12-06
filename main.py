import csv
import io
import json
import os
from collections import defaultdict
from datetime import datetime, timezone
from google.cloud import storage

storage_client = storage.Client()
OUTPUT_BUCKET = os.environ.get("OUTPUT_BUCKET", "")


def summarize_records(records: list[dict]) -> str:
    summary = defaultdict(lambda: {"units_sold": 0, "revenue": 0.0, "order_count": 0})

    for row in records:
        product = str(row["product"]).strip()
        units = int(row["units"])
        unit_price = float(row["unit_price"])

        summary[product]["units_sold"] += units
        summary[product]["revenue"] += units * unit_price
        summary[product]["order_count"] += 1

    buf = io.StringIO()
    fieldnames = ["product", "order_count", "units_sold", "avg_unit_price", "total_revenue"]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()

    for product, metrics in sorted(summary.items()):
        total_rev = round(metrics["revenue"], 2)
        total_units = metrics["units_sold"]
        avg_price = round(total_rev / total_units, 2) if total_units else 0.0
        writer.writerow({
            "product": product,
            "order_count": metrics["order_count"],
            "units_sold": total_units,
            "avg_unit_price": f"{avg_price:.2f}",
            "total_revenue": f"{total_rev:.2f}",
        })

    return buf.getvalue()


def process_sales_file(event: dict) -> None:
    if not OUTPUT_BUCKET:
        raise RuntimeError("Missing OUTPUT_BUCKET environment variable.")

    bucket_name = event["bucket"]
    file_name = event["name"]

    if not file_name.endswith(".json"):
        print(f"Skipping non-JSON file: {file_name}")
        return

    source_blob = storage_client.bucket(bucket_name).blob(file_name)
    records = json.loads(source_blob.download_as_text(encoding="utf-8"))
    csv_content = summarize_records(records)

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    out_name = f"sales_report_{stamp}.csv"
    out_blob = storage_client.bucket(OUTPUT_BUCKET).blob(out_name)
    out_blob.upload_from_string(csv_content, content_type="text/csv; charset=utf-8")
    print(f"Wrote gs://{OUTPUT_BUCKET}/{out_name}")
