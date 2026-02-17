import os
import random
from pymongo import MongoClient
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv()


def seed_database():
    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')
    users_col = db['users']

    # Seed Admin User
    admin_email = "admin@freshmart.ai"
    if not users_col.find_one({"email": admin_email}):
        users_col.insert_one({
            "email": admin_email,
            "password": generate_password_hash("admin123#"),
            "role": "admin"
        })
        print(f"Admin user {admin_email} created.")

    # Seed Sample Customer
    customer_email = "user@example.com"
    if not users_col.find_one({"email": customer_email}):
        users_col.insert_one({
            "email": customer_email,
            "password": generate_password_hash("user123"),
            "role": "customer"
        })
        print(f"Customer user {customer_email} created.")

    # Seed FMCG Products (1000 items)
    products_col = db['products']
    reviews_col = db['reviews']
    products_col.delete_many({})
    reviews_col.delete_many({})

    categories = ["Food", "Beverages", "Personal Care", "Cleaning", "Snacks"]

    # High-quality curated Unsplash IDs for each category
    curated_images = {
        "Food": [
            "1512621776939-91f1f114f9d8",  # Salad/Veg
            "1624204561-12fec90032e3",  # Rice/Grain
            "1586201375761-83865003e31c",  # Flour/Bread
            "1506368249639-73a05d6f6488",  # Pasta
            "1532139164160-270ac9641214",  # Spices
            "1559181567-c3190cb99ff2",  # Honey/Jam
            "1476224203421-9ac39bcd3342"  # Grains
        ],
        "Beverages": [
            "1544787210-282d9de921a2",  # Tea
            "1559056199-641a0ac8b55e",  # Coffee
            "1610839563044-89966d858343",  # Juice
            "1551024709-8f23befc6f87",  # Soda/Cola
            "1548964835-949439a03973",  # Milk/Almond
            "1560505101-31464303b306"  # Energy
        ],
        "Personal Care": [
            "1556228720-1957be6a9007",  # Shampoo/Bottle
            "1608248597279-f99d1605ec5d",  # SkinCare
            "1559599104-cd9e01d1617b",  # Lotion
            "1559599232-094eef46b432",  # Soap
            "1583944601440-74819855958f",  # Toothpaste
            "1620916566398-39f114307be8"  # Perfume
        ],
        "Cleaning": [
            "1585833800619-33d3c7c25256",  # Detergent
            "1584622650111-993a426fbf0a",  # Supplies
            "1563453392-197eb21b763b",  # Spray
            "1495556650817-21782206774c",  # Brush/Soap
            "1585829319222-3bb083fb00db"  # Disinfectant
        ],
        "Snacks": [
            "1621939514649-28b5fe2a88bb",  # Chips
            "1558961317-a98b04a09eb4",  # Cookies
            "1581798459218-936d94697428",  # Chocolate
            "1599599815771-3316ba846a6f",  # Nuts
            "1594488664821-683a33ef0db1"  # Popcorn
        ]
    }

    product_templates = {
        "Food": ["Organic Rice", "Wheat Flour", "Spices Mix", "Pasta", "Tomato Sauce", "Cereal", "Oats", "Jam", "Honey", "Olive Oil"],
        "Beverages": ["Green Tea", "Coffee Beans", "Energy Drink", "Fruit Juice", "Soda", "Mineral Water", "Almond Milk", "Protein Shake"],
        "Personal Care": ["Shampoo", "Soap", "Toothpaste", "Deodorant", "Face Wash", "Moisturizer", "Hair Gel", "Sunscreen"],
        "Cleaning": ["Detergent", "Dish Soap", "Glass Cleaner", "Floor Cleaner", "Air Freshener", "Toilet Cleaner", "Scrub Pads"],
        "Snacks": ["Potato Chips", "Cookies", "Chocolate Bar", "Nuts Mix", "Popcorn", "Crackers", "Granola Bar", "Dried Fruit"]
    }

    brands = ["FreshCo", "Naturals+", "PureLife", "DailyChoice",
              "EcoClean", "GlowUp", "QuickSnack", "Vitality", "Harvest", "Essence"]
    adjectives = ["Elite", "Royal", "Pure", "Artisan", "Zesty",
                  "Morning", "Cloud", "Velvet", "Glow", "Crunch"]
    sellers = ["Fresh Mart Retail", "Green Earth Traders",
               "Wellness Direct", "Daily Needs Mart", "SuperSave FMCG"]

    sample_reviews = [
        {"user": "Alice", "rating": 5,
            "comment": "Amazing quality, definitely buying again!"},
        {"user": "Bob", "rating": 4,
            "comment": "Great product but delivery was a bit slow."},
        {"user": "Charlie", "rating": 5,
            "comment": "Exactly what I was looking for. Highly recommend."},
        {"user": "David", "rating": 3, "comment": "It's okay, not the best I've had."},
        {"user": "Eve", "rating": 5, "comment": "Super fresh and worth every penny!"}
    ]

    generated_products = []

    for i in range(1000):
        cat = random.choice(categories)
        base_name = random.choice(product_templates[cat])
        adj = random.choice(adjectives)
        brand = random.choice(brands)
        name = f"{brand} {adj} {base_name}"

        # Consistent curved Unsplash IDs
        photo_id = random.choice(curated_images[cat])
        image_url = f"https://images.unsplash.com/photo-{photo_id}?auto=format&fit=crop&w=800&q=80"

        unit_price = round(random.uniform(5.00, 100.00), 2)
        original_price = round(unit_price * random.uniform(1.2, 1.8), 2)

        # Bulk Discount Implementation
        bulk_discounts = [
            {"threshold": 5, "discount": 0.1},
            {"threshold": 10, "discount": 0.2},
            {"threshold": 20, "discount": 0.3}
        ]

        rating = round(random.uniform(3.8, 5.0), 1)
        reviews_count = random.randint(50, 2000)
        prod_reviews = random.sample(sample_reviews, k=random.randint(2, 4))

        specifications = {
            "Brand": brand,
            "Package Quantity": f"{random.randint(1, 24)} Units",
            "Net Weight": f"{random.choice([100, 500, 1000, 2000, 5000])}g",
            "Seller": random.choice(sellers),
            "Shelf Life": f"{random.randint(6, 24)} Months",
            "Origin": random.choice(["United States", "India", "Italy", "Japan", "Mexico"])
        }

        product = {
            "name": name,
            "price": unit_price,
            "original_price": original_price,
            "category": cat,
            "description": f"The {name} is a high-quality {cat.lower()} product meticulously crafted for excellence. Sourced by {brand}, it offers superior {base_name.lower()} benefits and is a staple for modern households.",
            "specifications": specifications,
            "bulk_discounts": bulk_discounts,
            "image": image_url,
            "tags": [cat.lower(), brand.lower(), base_name.split()[-1].lower(), adj.lower()],
            "in_stock": True,
            "stock_count": random.randint(50, 500)
        }

        # Insert product first to get ID
        res = products_col.insert_one(product)
        p_id = res.inserted_id

        # Prepare reviews with product_id
        for rev in prod_reviews:
            review_to_insert = rev.copy()
            review_to_insert['product_id'] = p_id
            reviews_col.insert_one(review_to_insert)

    print("Successfully re-seeded with 1000 products and separate reviews collection.")


if __name__ == "__main__":
    seed_database()
