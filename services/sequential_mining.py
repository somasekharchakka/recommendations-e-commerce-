import os
import pandas as pd
from pymongo import MongoClient
from dotenv import load_dotenv
from collections import Counter, defaultdict

load_dotenv()


def run_sequential_mining():
    """
    Identifies common sequences of product purchases.
    Enhancement: Supports N-gram sequences (e.g., [Item A, Item B] -> Item C).
    """
    print("[Sequential Mining] Starting Advanced N-gram Mining...")

    MONGO_URI = os.getenv("MONGODB_URI")
    client = MongoClient(MONGO_URI)
    db = client.get_database('retail_db')

    # 1. Fetch orders sorted by date
    pipeline = [
        {"$sort": {"created_at": 1}},
        {"$group": {
            "_id": "$user_id",
            "purchases": {"$push": "$order_items.name"}
        }}
    ]

    user_flows = list(db.orders.aggregate(pipeline))
    if not user_flows:
        print("[Sequential Mining] No sequences found.")
        return

    # Bigram and Trigram counts
    transitions = []

    for flow in user_flows:
        if flow['_id'] == 'guest':
            continue

        # Flatten all items into one historical sequence for the user
        sequence = []
        for order_items in flow['purchases']:
            sequence.extend(order_items)

        if len(sequence) < 2:
            continue

        # 2-grams (A -> B)
        for i in range(len(sequence) - 1):
            transitions.append({
                "from": [sequence[i]],
                "to": sequence[i+1]
            })

        # 3-grams ([A, B] -> C)
        for i in range(len(sequence) - 2):
            transitions.append({
                "from": [sequence[i], sequence[i+1]],
                "to": sequence[i+2]
            })

    # 3. Analyze patterns
    # Key: tuple(from_items), Value: Counter(to_items)
    pattern_map = defaultdict(Counter)
    from_base_counts = Counter()

    for t in transitions:
        fr = tuple(t['from'])
        to = t['to']
        pattern_map[fr][to] += 1
        from_base_counts[fr] += 1

    final_patterns = []
    for fr_tuple, to_counts in pattern_map.items():
        total_for_fr = from_base_counts[fr_tuple]

        for to_item, count in to_counts.items():
            confidence = count / total_for_fr

            # Filter low impact patterns
            if count >= 2 or confidence > 0.5:
                final_patterns.append({
                    "from_items": list(fr_tuple),
                    "to_item": to_item,
                    "confidence": float(confidence),
                    "frequency": count,
                    "sequence_length": len(fr_tuple) + 1
                })

    # Sort: Prioritize longer sequences with high confidence
    final_patterns = sorted(final_patterns,
                            key=lambda x: (
                                x['sequence_length'], x['confidence']),
                            reverse=True)

    # 4. Store Results
    db.sequential_patterns.delete_many({})
    if final_patterns:
        # Note: 'to' can actually be multiple items if we aggregated them,
        # but usually sequential mining predicts the 'Next' single best item.
        # We can store variations of 'to' by grouping if needed.
        db.sequential_patterns.insert_many(final_patterns[:1000])
        print(
            f"[Sequential Mining] Stored {len(final_patterns)} patterns (Bigrams & Trigrams).")
    else:
        print("[Sequential Mining] No significant patterns discovered.")

    print("[Sequential Mining] Analysis completed.")


if __name__ == "__main__":
    run_sequential_mining()
