import os
from pymongo import MongoClient
from dotenv import load_dotenv
from collections import defaultdict
from itertools import combinations

load_dotenv()


def run_market_basket_analysis():
    """
    Finds product associations based on co-occurrence in orders.
    Optimized for sparse/smaller datasets by adjusting thresholds.
    """
    print("[Market Basket] Starting Analysis...")

    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    # 1. Load data
    orders = list(db.orders.find({}, {"order_items.name": 1}))
    if not orders:
        print("[Market Basket] No orders found.")
        return

    transactions = []
    for order in orders:
        items = list(set([item['name']
                     for item in order.get('order_items', [])]))
        if len(items) >= 2:
            transactions.append(items)

    total_transactions = len(transactions)
    if total_transactions < 5:
        print(
            f"[Market Basket] Not enough multi-item transactions ({total_transactions}).")
        return

    print(
        f"[Market Basket] Processing {total_transactions} transactions with 2+ items...")

    # 2. Count Occurrences
    item_counts = defaultdict(int)
    pair_counts = defaultdict(int)

    for transaction in transactions:
        for item in transaction:
            item_counts[item] += 1
        for pair in combinations(sorted(transaction), 2):
            pair_counts[pair] += 1

    # 3. Generate Association Rules
    # Using very low thresholds to ensure results for limited seed data
    min_support_count = 2
    min_confidence = 0.05

    rules = []
    for pair, count in pair_counts.items():
        if count >= min_support_count:
            item_a, item_b = pair

            support = count / total_transactions

            # Rule: A -> B
            conf_a_b = count / item_counts[item_a]
            if conf_a_b >= min_confidence:
                lift = conf_a_b / (item_counts[item_b] / total_transactions)
                rules.append({
                    "antecedent": item_a,
                    "consequent": item_b,
                    "support": float(support),
                    "confidence": float(conf_a_b),
                    "lift": float(lift),
                    "frequency": count
                })

            # Rule: B -> A
            conf_b_a = count / item_counts[item_b]
            if conf_b_a >= min_confidence:
                lift = conf_b_a / (item_counts[item_a] / total_transactions)
                rules.append({
                    "antecedent": item_b,
                    "consequent": item_a,
                    "support": float(support),
                    "confidence": float(conf_b_a),
                    "lift": float(lift),
                    "frequency": count
                })

    # Sort by Lift (strength of association)
    rules = sorted(rules, key=lambda x: x['lift'], reverse=True)

    # 4. Store Results
    db.market_basket_analytics.delete_many({})
    if rules:
        db.market_basket_analytics.insert_many(rules[:1000])
        print(f"[Market Basket] Discovered {len(rules)} association rules.")
    else:
        print("[Market Basket] No rules met the minimum thresholds.")

    print("[Market Basket] Analysis completed.")


if __name__ == "__main__":
    run_market_basket_analysis()
