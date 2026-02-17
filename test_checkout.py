from pymongo import MongoClient
from bson.objectid import ObjectId
import os
from dotenv import load_dotenv
import datetime

load_dotenv()
MONGO_URI = os.getenv("MONGODB_URI")
client = MongoClient(MONGO_URI)
db = client.get_database('retail_db')


def test_checkout_logic():
    # Find a cart with items
    cart_doc = db.carts.find_one(
        {"items": {"$exists": True, "$not": {"$size": 0}}})
    if not cart_doc:
        print("No non-empty cart found in DB")
        return

    user_id = cart_doc['user_id']
    user = db.users.find_one({"_id": ObjectId(user_id)}) if (
        user_id and len(user_id) == 24) else None
    if not user:
        user = {"email": "test@example.com"}  # Mock user if not found

    print(f"Testing for user_id: {user_id}")

    user_cart = db.carts.find_one({"user_id": user_id})
    if not user_cart:
        print("No cart found for user")
        return

    raw_items = user_cart.get('items', [])
    print(f"Raw items: {raw_items}")

    hydrated = []
    for item in raw_items:
        try:
            product = db.products.find_one(
                {"_id": ObjectId(item['product_id'])})
            if product:
                qty = item['quantity']
                # Mock calculate_item_total
                price = float(product['price'])
                item_total = price * qty
                hydrated.append({
                    "name": product['name'],
                    "quantity": qty,
                    "total": item_total
                })
        except Exception as e:
            print(f"Error hydrating item {item}: {e}")

    print(f"Hydrated items: {hydrated}")

    if not hydrated:
        print("No items to checkout")
        return

    order = {
        "user_id": user_id,
        "user_email": user['email'],
        "items": hydrated,
        "total": sum(i['total'] for i in hydrated),
        "status": "Processing",
        "created_at": datetime.datetime.utcnow()
    }

    try:
        res = db.orders.insert_one(order)
        print(f"Order created with ID: {res.inserted_id}")
    except Exception as e:
        print(f"Error inserting order: {e}")


if __name__ == "__main__":
    test_checkout_logic()
