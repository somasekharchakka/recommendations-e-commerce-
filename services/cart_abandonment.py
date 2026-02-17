import os
import datetime
from pymongo import MongoClient
from dotenv import load_dotenv
from bson.objectid import ObjectId

load_dotenv()


def run_cart_abandonment():
    """
    Identifies users who have items in their cart and haven't checked out yet.
    Adjusted for seed data and production-grade logic.
    """
    print("[Cart Abandonment] Starting Batch Job...")

    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    # Logic:
    # For seed data visibility, we check carts older than 1 minute.
    # In production, this would be 1-2 hours.
    threshold_minutes = 1
    abandonment_threshold = datetime.datetime.utcnow(
    ) - datetime.timedelta(minutes=threshold_minutes)

    print(
        f"[Cart Abandonment] Scanning carts older than {threshold_minutes} minute(s)...")

    # 1. Find non-empty carts
    potentially_abandoned = list(db.carts.find({
        "items": {"$not": {"$size": 0}},
        "updated_at": {"$lt": abandonment_threshold}
    }))

    abandonment_results = []

    # Pre-cache product prices for performance
    all_products = {str(p['_id']): p['price']
                    for p in db.products.find({}, {"_id": 1, "price": 1})}

    for cart in potentially_abandoned:
        user_id = cart.get('user_id')
        last_updated = cart.get('updated_at')

        # 2. Check for orders placed AFTER the cart was last updated
        # This confirms they didn't just check out this specific cart
        recent_order = db.orders.find_one({
            "user_id": user_id,
            "created_at": {"$gt": last_updated}
        })

        if not recent_order:
            # Calculate actual revenue based on current prices
            total_rev = 0
            for item in cart['items']:
                p_id = item['product_id']
                qty = item.get('quantity', 1)
                price = all_products.get(p_id, 0)
                total_rev += (price * qty)

            abandonment_results.append({
                "user_id": user_id,
                "cart_id": str(cart['_id']),
                "items_count": len(cart['items']),
                "potential_revenue": round(total_rev, 2),
                "last_active": last_updated,
                "detected_at": datetime.datetime.utcnow(),
                "status": "Targeted"
            })

    # 3. Store Results
    db.cart_abandonment_events.delete_many({})
    if abandonment_results:
        # Sort by revenue to prioritize high-value customers
        abandonment_results = sorted(
            abandonment_results, key=lambda x: x['potential_revenue'], reverse=True)
        db.cart_abandonment_events.insert_many(abandonment_results)
        print(
            f"[Cart Abandonment] Successfully identified {len(abandonment_results)} abandonment events.")
    else:
        print("[Cart Abandonment] No abandonment detected with current threshold.")

    print("[Cart Abandonment] Analysis completed.")


if __name__ == "__main__":
    run_cart_abandonment()
