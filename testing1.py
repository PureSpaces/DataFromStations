from datetime import datetime
import os
import pandas as pd
import requests

# Secrets & Config
API_KEY = os.environ.get("AAI_API_KEY")
CSV_FILE = "almaty_pm25_data.csv"

TARGET_KEYWORDS = ["№153", "Museum of Arts", "Rahat", "Almağül"]


def parse_timestamp(ts_str):
    """Splits ISO timestamp string into separate date (YYYY-MM-DD) and hour (HH:00) strings."""
    if not ts_str:
        return None, None
    try:
        dt = datetime.fromisoformat(ts_str)
        return dt.strftime("%Y-%m-%d"), dt.strftime("%H:00")
    except ValueError:
        return None, None


def extract_pm25_data(data):
    records = []
    payload = data.get("data", []) if isinstance(data, dict) else data
    items = payload if isinstance(payload, list) else [payload]

    for item in items:
        if not isinstance(item, dict):
            continue

        station_name = item.get("location_name", "Unknown Station")

        # Filter for target station keywords directly during extraction
        if any(
            kw.lower() in station_name.lower() for kw in TARGET_KEYWORDS
        ):
            # Check for 'hour' first (from earlier sample), fall back to 'last_measurement'
            raw_time = item.get("hour") or item.get("last_measurement")
            date_str, hour_str = parse_timestamp(raw_time)

            records.append(
                {
                    "date": date_str,
                    "hour": hour_str,
                    "station_name": station_name,
                    "pm2.5": item.get("pm25_avg"),
                }
            )

    return records


def fetch_and_save_data():
    if not API_KEY:
        print("❌ Error: AAI_API_KEY environment variable is missing.")
        return

    headers = {"x-api-key": API_KEY, "Accept": "application/json"}
    url = "https://backend.air.org.kz/v1/measurements/map"

    try:
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        records = extract_pm25_data(response.json())
        new_df = pd.DataFrame(records)

        if new_df.empty:
            print("⚠️ No matching data found for target stations.")
            return

        # Merge with existing CSV if present
        if os.path.exists(CSV_FILE):
            existing_df = pd.read_csv(CSV_FILE)
            combined_df = pd.concat([existing_df, new_df], ignore_index=True)
            # Prevent duplicate hourly readings for the same station
            combined_df.drop_duplicates(
                subset=["date", "hour", "station_name"],
                keep="last",
                inplace=True,
            )
        else:
            combined_df = new_df

        combined_df.to_csv(CSV_FILE, index=False)
        print(
            f"✅ Successfully updated {CSV_FILE} with {len(new_df)} record(s)."
        )

    except requests.exceptions.RequestException as e:
        print(f"❌ API Error: {e}")


if __name__ == "__main__":
    fetch_and_save_data()


print("File location:", os.path.abspath("almaty_pm25_data.csv"))
