from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()
MONGO_URI = os.getenv("MONGODB_URI")
client = MongoClient(MONGO_URI)
db = client.get_database('retail_db')


def migrate_orders():
    print("Renaming 'items' field to 'order_items' in orders collection...")
    result = db.orders.update_many(
        {"items": {"$exists": True}},
        {"$rename": {"items": "order_items"}}
    )
    print(f"Modified {result.modified_count} documents.")


if __name__ == "__main__":
    migrate_orders()
