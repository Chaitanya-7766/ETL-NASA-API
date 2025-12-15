import os
import time
import pandas as pd
import requests
from supabase import create_client
from dotenv import load_dotenv

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_KEY")
)

def load_to_supabase():
    csv_path = "../data/staged/nasa_cleaned.csv"
    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"Missing file: {csv_path}")

    df = pd.read_csv(csv_path)
    # Convert date & timestamp → strings
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["inserted_at"] = pd.to_datetime(df["inserted_at"]).dt.strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    # Ensure images folder exists
    images_dir = "../data/images"
    os.makedirs(images_dir, exist_ok=True)
    batch_size = 20
    # Batch Insert Loop (same pattern as weather loader)
    for i in range(0, len(df), batch_size):
        batch_df = df.iloc[i:i + batch_size]
        # Replace NaN → None
        batch = batch_df.where(pd.notnull(batch_df), None).to_dict("records")
        values = []
        for r in batch:
            # Download image
            if r.get("image_url"):
                try:
                    image_url = r["image_url"]
                    response = requests.get(image_url, timeout=30)
                    response.raise_for_status()
                    ext = os.path.splitext(image_url)[1] or ".jpg"
                    image_path = f"{images_dir}/apod_{r['date']}{ext}"
                    if not os.path.exists(image_path):
                        with open(image_path, "wb") as f:
                            f.write(response.content)
                        print(f"Image saved: {image_path}")
                except Exception as e:
                    print(f"Image download failed: {e}")
            title = r["title"].replace("'", "''")
            explanation = r["explanation"].replace("'", "''")
            values.append(
                f"('{r['date']}', "
                f"'{title}', "
                f"'{explanation}', "
                f"'{r['media_type']}', "
                f"'{r['image_url']}', "
                f"'{r['inserted_at']}')"
            )
        insert_sql = (
            "INSERT INTO nasa_apod "
            "(date, title, explanation, media_type, image_url, inserted_at) "
            f"VALUES {','.join(values)};"
        )
        # Execute SQL via RPC
        supabase.rpc("execute_sql", {"query": insert_sql}).execute()
        print(f"Inserted rows {i + 1} → {min(i + batch_size, len(df))}")
    print("Finished loading NASA APOD data.")
if __name__ == "__main__":
    load_to_supabase()