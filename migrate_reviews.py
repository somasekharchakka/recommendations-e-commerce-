import os
from pymongo import MongoClient
from bson.objectid import ObjectId
from dotenv import load_dotenv

load_dotenv()


def migrate_reviews():
    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    products_col = db['products']
    reviews_col = db['reviews']

    print("Starting migration...")
    products = list(products_col.find())

    new_reviews = []

    for product in products:
        p_id = product['_id']
        reviews = product.get('reviews', [])

        for review in reviews:
            # Add product_id reference
            review['product_id'] = p_id
            new_reviews.append(review)

        # Remove reviews, rating, and reviews_count from product
        products_col.update_one(
            {"_id": p_id},
            {"$unset": {"reviews": "", "rating": "", "reviews_count": ""}}
        )

    if new_reviews:
        reviews_col.insert_many(new_reviews)
        print(f"Migrated {len(new_reviews)} reviews to 'reviews' collection.")

    print("Migration complete. Products collection cleaned.")


if __name__ == "__main__":
    migrate_reviews()
