import os
import random
import datetime
from datetime import timezone
from pymongo import MongoClient
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv
from bson.objectid import ObjectId

load_dotenv()


def seed_activity():
    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    users_col = db['users']
    products_col = db['products']
    carts_col = db['carts']
    orders_col = db['orders']

    # Clear existing activity (optional, but requested for a "seed")
    # We'll keep the admin and initial customer from seed_db if they exist
    # But for a full 1000 user seed, it's cleaner to start fresh or add to it.
    # The user said "seed it with ... 1000 users", implying a fresh batch or total.
    users_col.delete_many(
        {"role": "customer", "email": {"$regex": "^seed_user_"}})
    carts_col.delete_many({})
    orders_col.delete_many({})

    print("Fetching products...")
    all_products = list(products_col.find())
    if not all_products:
        print("No products found. Please run seed_db.py first.")
        return

    print(f"Found {len(all_products)} products.")

    genders = ["Male", "Female", "Other", "Prefer not to say"]
    cities = ["Mumbai", "Delhi", "Bangalore", "Hyderabad",
              "Ahmedabad", "Chennai", "Kolkata", "Surat", "Pune", "Jaipur"]

    users = []
    print("Generating 1000 users...")
    password_hash = generate_password_hash("password123")
    for i in range(1, 1001):
        first_name = random.choice(
            ["Arjun", "Vihaan", "Aditya", "Sai", "Ishaan", "Aavya", "Ananya", "Diya", "Myra", "Saanvi"])
        last_name = random.choice(
            ["Sharma", "Verma", "Gupta", "Malhotra", "Kapoor", "Singh", "Iyer", "Reddy", "Patel", "Khan"])
        email = f"seed_user_{i}@example.in"
        age = random.randint(18, 65)
        gender = random.choice(genders)

        # Consistent DOB with age
        year = 2026 - age
        month = random.randint(1, 12)
        day = random.randint(1, 28)
        dob = f"{year}-{month:02d}-{day:02d}"

        phone = f"+91 {random.randint(70000, 99999)} {random.randint(10000, 99999)}"
        city = random.choice(cities)

        user = {
            "email": email,
            "password": password_hash,
            "first_name": first_name,
            "last_name": last_name,
            "age": age,
            "gender": gender,
            "dob": dob,
            "phone": phone,
            "city": city,
            "role": "customer",
            "created_at": datetime.datetime.now(timezone.utc) - datetime.timedelta(days=random.randint(30, 365))
        }
        users.append(user)

    result = users_col.insert_many(users)
    user_ids = result.inserted_ids
    print(f"Successfully created 1000 users.")

    # Distribution logic:
    # 1. 150 users: Nothing.
    # 2. 350 users: 1 Cart each.
    # 3. 300 users: 1 Order each. (150 of these also get a cart)
    # 4. 200 users: 2 Orders each.

    user_pool_none = user_ids[:150]
    user_pool_cart_only = user_ids[150:500]
    user_pool_once = user_ids[500:800]
    user_pool_multi = user_ids[800:1000]

    # Carts: 350 (from pool 2) + 150 (from pool 3 & 4) = 500
    cart_users = list(user_pool_cart_only) + \
        random.sample(list(user_pool_once) + list(user_pool_multi), 150)

    carts = []
    print("Generating 500 carts...")
    for u_id in cart_users:
        items = []
        for _ in range(random.randint(1, 5)):
            prod = random.choice(all_products)
            items.append({
                "product_id": str(prod['_id']),
                "quantity": random.randint(1, 3)
            })
        carts.append({
            "user_id": str(u_id),
            "items": items,
            "updated_at": datetime.datetime.now(timezone.utc)
        })

    if carts:
        carts_col.insert_many(carts)
    print(f"Successfully created 500 carts.")

    # Orders: 300 (pool 3) + 400 (pool 4) = 700
    orders = []
    print("Generating 700 orders...")

    # Pool 3: 1 order each
    for u_id in user_pool_once:
        orders.append(generate_order(u_id, all_products))

    # Pool 4: 2 orders each
    for u_id in user_pool_multi:
        orders.append(generate_order(u_id, all_products))
        orders.append(generate_order(u_id, all_products))

    if orders:
        orders_col.insert_many(orders)
    print(f"Successfully created 700 orders.")


def generate_order(user_id, all_products):
    items = []
    total = 0
    for _ in range(random.randint(1, 6)):
        prod = random.choice(all_products)
        qty = random.randint(1, 4)

        # Calculate price with some discount simulation if needed, but keeping it simple for seed
        price = prod['price']
        item_total = price * qty

        items.append({
            "name": prod['name'],
            "quantity": qty,
            "total": round(item_total, 2)
        })
        total += item_total

    return {
        "user_id": str(user_id),
        # Placeholder email link
        "user_email": f"seed_user_id_{user_id}@example.in",
        "order_items": items,
        "total": round(total, 2),
        "status": random.choice(["Delivered", "Processing", "Shipped", "Cancelled"]),
        "created_at": datetime.datetime.now(timezone.utc) - datetime.timedelta(days=random.randint(1, 25))
    }


if __name__ == "__main__":
    seed_activity()
