import os
import pandas as pd
import numpy as np
from pymongo import MongoClient
from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import datetime
from datetime import timezone

load_dotenv()


def run_customer_similarity():
    """
    Calculates similarity between users based on their purchase history 
    and stores the top N similar users for each customer.
    """
    print("[Customer Similarity] Starting analysis...")

    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    # 1. Fetch orders and build user-product mapping
    orders = list(db.orders.find({}, {"user_id": 1, "order_items.name": 1}))
    if not orders:
        print("[Customer Similarity] No orders found to calculate similarity.")
        return

    user_purchases = {}
    for order in orders:
        u_id = order.get('user_id')
        if u_id == 'guest':
            continue

        items = [item['name'] for item in order.get('order_items', [])]
        if u_id not in user_purchases:
            user_purchases[u_id] = []
        user_purchases[u_id].extend(items)

    if not user_purchases:
        print("[Customer Similarity] Not enough customer purchase data.")
        return

    # 2. Represent users as text (comma separated product names)
    user_ids = list(user_purchases.keys())
    user_docs = [" ".join(user_purchases[uid]) for uid in user_ids]

    # 3. Vectorize and calculate Cosine Similarity
    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(user_docs)

    sim_matrix = cosine_similarity(tfidf_matrix)

    # 4. Extract top matches for each user
    similarity_data = []
    top_n = 5

    for idx, u_id in enumerate(user_ids):
        # Get similarities for current user, sort, and exclude self (index idx)
        scores = list(enumerate(sim_matrix[idx]))
        scores = sorted(scores, key=lambda x: x[1], reverse=True)

        similar_users = []
        for s_idx, score in scores:
            if s_idx == idx:
                continue
            if score < 0.05:
                break  # Lowered threshold for seed data

            similar_users.append({
                "user_id": user_ids[s_idx],
                "score": float(score)
            })
            if len(similar_users) >= top_n:
                break

        if similar_users:
            similarity_data.append({
                "user_id": u_id,
                "similar_customers": similar_users,
                "updated_at": datetime.datetime.now(timezone.utc)
            })

    # 5. Store in MongoDB
    db.customer_similarities.delete_many({})
    if similarity_data:
        db.customer_similarities.insert_many(similarity_data)
        print(
            f"[Customer Similarity] Stored similarity profiles for {len(similarity_data)} users.")
    else:
        print("[Customer Similarity] No meaningful similarities found between users.")

    print("[Customer Similarity] Analysis completed.")


if __name__ == "__main__":
    run_customer_similarity()
