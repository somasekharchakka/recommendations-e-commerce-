import os
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
from bson.objectid import ObjectId
import datetime
from datetime import timezone

load_dotenv()


def run_context_recommendation():
    """
    Generates multi-source personalized recommendations for each user based on:
    1. Historical Orders (Long-term interest)
    2. Current Cart Items (Immediate intent)
    3. Recent Searches (Explicit interest)
    """
    print("[Context Recommendation] Starting multi-source engine...")

    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    # 1. Fetch all users and products
    users = list(db.users.find({"role": "customer"}, {"_id": 1}))
    # Get all products with basic info for matching
    all_products = list(db.products.find(
        {}, {"name": 1, "category": 1, "tags": 1}))

    contextual_recs = []

    for user in users:
        u_id = str(user['_id'])

        # Sources of interest
        interest_tags = []
        interest_categories = []
        interacted_product_names = set()

        # Source A: Historical Orders
        orders = list(db.orders.find(
            {"user_id": u_id}, {"order_items.name": 1}))
        for o in orders:
            for item in o.get('order_items', []):
                interacted_product_names.add(item['name'])

        # Source B: Cart Items
        cart = db.carts.find_one({"user_id": u_id})
        if cart:
            for item in cart.get('items', []):
                # We need to find the product name for these IDs
                p = db.products.find_one(
                    {"_id": ObjectId(item['product_id'])}, {"name": 1})
                if p:
                    interacted_product_names.add(p['name'])

        # Source C: Recent Searches
        searches = list(db.searches.find(
            {"user_id": u_id}).sort("timestamp", -1).limit(10))
        search_tags = []
        for s in searches:
            search_tags.extend(s.get('query_tags', []))

        # Extract context from interacted products
        for p in all_products:
            if p['name'] in interacted_product_names:
                interest_categories.append(p.get('category'))
                interest_tags.extend(p.get('tags', []))

        # Add search tags to the pool
        interest_tags.extend(search_tags)

        if not interest_tags and not interest_categories:
            continue

        # Score all products
        scored_recommendations = []
        user_tag_counter = pd.Series(
            interest_tags).value_counts().to_dict() if interest_tags else {}
        user_cat_counter = pd.Series(interest_categories).value_counts(
        ).to_dict() if interest_categories else {}

        for p in all_products:
            # Don't recommend what they already bought/carted
            if p['name'] in interacted_product_names:
                continue

            score = 0
            # Category match bonus
            p_cat = p.get('category')
            if p_cat in user_cat_counter:
                score += user_cat_counter[p_cat] * 5

            # Tag match bonus
            for tag in p.get('tags', []):
                if tag in user_tag_counter:
                    score += user_tag_counter[tag] * 2

            if score > 0:
                scored_recommendations.append({
                    "product_id": str(p['_id']),
                    "name": p['name'],
                    "score": score,
                    "category": p_cat
                })

        # Sort and take top 20 for variety
        scored_recommendations = sorted(
            scored_recommendations, key=lambda x: x['score'], reverse=True)[:20]

        if scored_recommendations:
            contextual_recs.append({
                "user_id": u_id,
                "recommendations": scored_recommendations,
                "sources": {
                    "has_orders": len(orders) > 0,
                    "has_cart": bool(cart),
                    "has_searches": len(searches) > 0
                },
                "updated_at": datetime.datetime.now(timezone.utc)
            })

    # 3. Store Results
    db.contextual_recs.delete_many({})
    if contextual_recs:
        db.contextual_recs.insert_many(contextual_recs)
        print(
            f"[Context Recommendation] Generated multi-source recommendations for {len(contextual_recs)} users.")
    else:
        print("[Context Recommendation] No recommendations generated.")

    print("[Context Recommendation] Analysis completed.")


if __name__ == "__main__":
    run_context_recommendation()
