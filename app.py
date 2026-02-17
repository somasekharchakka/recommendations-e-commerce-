import os
from flask import Flask, render_template, jsonify, request, redirect, url_for, session, make_response
from pymongo import MongoClient
from werkzeug.security import check_password_hash, generate_password_hash
from flask_session import Session
from dotenv import load_dotenv
import random
from bson.objectid import ObjectId
import datetime
from datetime import timedelta, timezone
import csv
import io

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'super-secret-key')
app.config['SESSION_TYPE'] = 'filesystem'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
Session(app)

# MongoDB Connection
MONGO_URI = os.getenv("MONGODB_URI")
client = MongoClient(MONGO_URI)
db = client.get_database('retail_db')

# --- Recommendation Simulation (Representing Batch Models) ---


def get_products_with_stats(match_query=None, limit=50):
    pipeline = []
    if match_query:
        pipeline.append({"$match": match_query})

    pipeline.extend([
        {"$lookup": {
            "from": "reviews",
            "localField": "_id",
            "foreignField": "product_id",
            "as": "review_data"
        }},
        {"$addFields": {
            "rating": {"$ifNull": [{"$avg": "$review_data.rating"}, 0]},
            "reviews_count": {"$size": "$review_data"}
        }},
        {"$project": {"review_data": 0}}
    ])

    if limit:
        pipeline.append({"$limit": limit})

    return list(db.products.aggregate(pipeline))


def get_similar_products(query_tags, limit=4):
    """Simulates Customer Similarity ranking for search and home."""
    all_products = get_products_with_stats(limit=None)
    scored_products = []

    for product in all_products:
        p_tags = set(product.get('tags', []))
        q_tags = set(query_tags)
        # Simple Jaccard similarity simulation
        if not q_tags:
            score = random.random()
        else:
            intersection = p_tags.intersection(q_tags)
            union = p_tags.union(q_tags)
            score = len(intersection) / len(union) if union else 0

        scored_products.append((product, score))

    # Sort by score descending
    scored_products.sort(key=lambda x: x[1], reverse=True)
    return [p[0] for p in scored_products[:limit]]


def get_market_basket_recs(cart_items, limit=4):
    """Uses market_basket_analytics to find frequently bought together items."""
    if not cart_items:
        return []

    item_names = [item['name'] for item in cart_items]

    # Query rules where antecedent is in the cart
    rules = list(db.market_basket_analytics.find({
        "antecedent": {"$in": item_names},
        "consequent": {"$nin": item_names}
    }).sort([("lift", -1), ("confidence", -1)]).limit(limit * 2))

    # Get unique product names from rules
    suggested_names = []
    seen = set(item_names)
    for r in rules:
        p_name = r['consequent']
        if p_name not in seen:
            suggested_names.append(p_name)
            seen.add(p_name)
        if len(suggested_names) >= limit:
            break

    if not suggested_names:
        # Global fallback: top rules from the entire collection
        global_rules = list(db.market_basket_analytics.find({
            "consequent": {"$nin": item_names}
        }).sort([("lift", -1), ("confidence", -1)]).limit(limit))
        suggested_names = [r['consequent'] for r in global_rules]

    return get_products_with_stats({"name": {"$in": suggested_names[:limit]}})


def calculate_item_total(item, quantity):
    """Calculates discounted price based on quantity."""
    base_price = float(item['price'])
    bulk_discounts = item.get('bulk_discounts', [])

    # Apply highest applicable discount
    applicable_discount = 0
    for d in sorted(bulk_discounts, key=lambda x: x['threshold'], reverse=True):
        if quantity >= d['threshold']:
            applicable_discount = d['discount']
            break

    final_unit_price = base_price * (1 - applicable_discount)
    return round(final_unit_price * quantity, 2)

# --- Access Control ---


def is_admin():
    return session.get('user_role') == 'admin'

# --- Routes ---


@app.route('/')
def index():
    category = request.args.get('category')
    user_id = session.get('user_id')

    # Personalized Recommendations Tiers
    recs_interests = []
    recs_people_bought = []
    recs_purchases = []

    if user_id and not category:
        # 1. Based on your interests (contextual_recs)
        context_doc = db.contextual_recs.find_one({"user_id": user_id})
        if context_doc:
            p_ids = [ObjectId(r['product_id'])
                     for r in context_doc.get('recommendations', [])]
            if p_ids:
                recs_interests = get_products_with_stats(
                    {"_id": {"$in": p_ids[:6]}})

        # 2. People like you also bought (customer_similarities)
        sim_doc = db.customer_similarities.find_one({"user_id": user_id})
        if sim_doc:
            similar_user_ids = [s['user_id']
                                for s in sim_doc.get('similar_customers', [])]
            pipeline = [
                {"$match": {"user_id": {"$in": similar_user_ids}}},
                {"$unwind": "$order_items"},
                {"$group": {"_id": "$order_items.name", "count": {"$sum": 1}}},
                {"$sort": {"count": -1}},
                {"$limit": 6}
            ]
            common_items = list(db.orders.aggregate(pipeline))
            common_item_names = [i['_id'] for i in common_items]
            recs_people_bought = get_products_with_stats(
                {"name": {"$in": common_item_names}})

        # 3. Frequently Bought together logic moved to cart page

        # 4. Based on your purchases (sequential_patterns)
        # Fetch multiple recent orders to provide a variety of recommendations
        recent_orders = list(db.orders.find(
            {"user_id": user_id}).sort("created_at", -1).limit(5))

        if recent_orders:
            # Collect items while keeping track of recency (index in the list)
            item_recency_map = {}
            for i, order in enumerate(recent_orders):
                # Weight: latest order (i=0) gets 1.0, next gets 0.8, etc.
                weight = max(0, 1.0 - (i * 0.2))
                for item in order.get('order_items', []):
                    name = item['name']
                    if name not in item_recency_map:
                        item_recency_map[name] = weight

            # Search patterns where 'from_items' includes any of our recent items
            recent_item_names = list(item_recency_map.keys())
            patterns = list(db.sequential_patterns.find({
                "from_items": {"$in": recent_item_names}
            }))

            # Score candidates: confidence * recency_weight
            candidate_scores = {}
            for p in patterns:
                to_item = p['to_item']
                if to_item in recent_item_names:
                    continue  # Skip items already bought recently

                # Use the max weight of any from_item in the pattern
                p_weight = max([item_recency_map.get(f, 0)
                               for f in p['from_items']])
                score = p['confidence'] * p_weight

                if score > candidate_scores.get(to_item, 0):
                    candidate_scores[to_item] = score

            # Sort candidate items by score and get top names
            top_candidate_names = sorted(
                candidate_scores.items(), key=lambda x: x[1], reverse=True)[:6]
            recs_purchases = get_products_with_stats(
                {"name": {"$in": [n[0] for n in top_candidate_names]}})

    # Fallback recommendations if authenticated user has no specific data
    if user_id and not recs_interests and not category:
        user_interest = ['gaming', 'ai']
        recs_interests = get_similar_products(user_interest, limit=6)

    if category:
        products = get_products_with_stats({"category": category}, limit=50)
    else:
        products = get_products_with_stats(limit=50)

    categories = db.products.distinct("category")
    return render_template('shop.html',
                           products=products,
                           recs_interests=recs_interests,
                           recs_people_bought=recs_people_bought,
                           recs_purchases=recs_purchases,
                           categories=categories,
                           current_category=category)


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        first_name = request.form.get('first_name')
        last_name = request.form.get('last_name')
        age = request.form.get('age')
        gender = request.form.get('gender')
        dob = request.form.get('dob')
        phone = request.form.get('phone')
        city = request.form.get('city')

        if db.users.find_one({"email": email}):
            return render_template('signup.html', error="Email already exists")

        db.users.insert_one({
            "email": email,
            "password": generate_password_hash(password),
            "first_name": first_name,
            "last_name": last_name,
            "age": age,
            "gender": gender,
            "dob": dob,
            "phone": phone,
            "city": city,
            "role": "customer",
            "created_at": datetime.datetime.now(timezone.utc)
        })
        return redirect(url_for('login'))
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = db.users.find_one({"email": email, "role": "customer"})

        if user and check_password_hash(user['password'], password):
            session.permanent = True
            session['user_id'] = str(user['_id'])
            session['user_role'] = user.get('role')
            session['user_email'] = user['email']
            session['first_name'] = user.get('first_name', 'User')
            session['just_logged_in'] = True

            # Load cart count
            user_cart = db.carts.find_one({"user_id": session['user_id']})
            if user_cart:
                session['cart_count'] = sum(i['quantity']
                                            for i in user_cart.get('items', []))
            else:
                session['cart_count'] = 0

            return redirect(url_for('index'))
        return render_template('login.html', error="Invalid customer credentials", role="User")

    return render_template('login.html', role="User")


@app.route('/profile')
def profile():
    if not session.get('user_id'):
        return redirect(url_for('login'))

    user = db.users.find_one({"_id": ObjectId(session['user_id'])})
    return render_template('profile.html', user=user)


@app.route('/orders')
def orders():
    if not session.get('user_id'):
        return redirect(url_for('login'))

    user_id = session.get('user_id')
    user_orders = list(db.orders.find(
        {"user_id": user_id}).sort("created_at", -1))

    # Convert ObjectIds for template
    for order in user_orders:
        order['_id'] = str(order['_id'])

    return render_template('orders.html', orders=user_orders)


@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = db.users.find_one({"email": email, "role": "admin"})

        if user and check_password_hash(user['password'], password):
            session.permanent = True
            session['user_id'] = str(user['_id'])
            session['user_role'] = user.get('role')
            session['user_email'] = user['email']
            return redirect(url_for('admin_dashboard'))
        return render_template('login.html', error="Invalid admin credentials", role="Admin")

    return render_template('login.html', role="Admin")


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


@app.route('/search')
def search():
    query = request.args.get('q', '')
    if not query:
        return redirect(url_for('index'))

    query_tags = query.lower().split()

    # Log search
    db.searches.insert_one({
        "query": query,
        "query_tags": query_tags,
        "user_id": session.get('user_id'),
        "timestamp": datetime.datetime.now(timezone.utc)
    })

    # Rank search results using Customer Similarity logic
    results = get_similar_products(query_tags, limit=10)
    return render_template('search_results.html', results=results, query=query)


@app.route('/admin/dashboard')
def admin_dashboard():
    if not is_admin():
        return redirect(url_for('admin_login'))
    return render_template('dashboard.html')


@app.route('/product/<product_id>')
def product_details(product_id):
    try:
        p_oid = ObjectId(product_id)
        # Get product with stats
        products = get_products_with_stats({"_id": p_oid}, limit=1)
        if not products:
            return redirect(url_for('index'))

        product = products[0]
        # Fetch reviews separately
        reviews = list(db.reviews.find({"product_id": p_oid}))
        product['reviews'] = reviews

    except:
        return redirect(url_for('index'))
    return render_template('product_details.html', product=product)


@app.route('/cart', methods=['GET', 'POST'])
def cart():
    # Helper to get cart contents (hydrated)
    def get_hydrated_cart():
        raw_items = []
        if session.get('user_id'):
            user_cart = db.carts.find_one({"user_id": session['user_id']})
            raw_items = user_cart['items'] if user_cart else []
        else:
            raw_items = session.get('cart_items', [])

        # Hydrate with full product data and calculate totals
        hydrated = []
        for item in raw_items:
            product = db.products.find_one(
                {"_id": ObjectId(item['product_id'])})
            if product:
                product['_id'] = str(product['_id'])
                qty = item['quantity']
                item_total = calculate_item_total(product, qty)
                hydrated.append({
                    "product": product,
                    "quantity": qty,
                    "total": item_total,
                    "unit_price": product['price']
                })
        return hydrated

    # Helper to save cart items
    def save_cart_items(hydrated_items):
        # Convert back to raw (id and qty)
        raw = [{"product_id": str(
            i['product']['_id']), "quantity": i['quantity']} for i in hydrated_items]
        if session.get('user_id'):
            db.carts.update_one(
                {"user_id": session['user_id']},
                {"$set": {"items": raw}},
                upsert=True
            )
        else:
            session['cart_items'] = raw
            session['cart_count'] = sum(i['quantity'] for i in hydrated_items)
            session.modified = True

    if request.method == 'POST':
        product_id = request.form.get('product_id')
        qty = int(request.form.get('quantity', 1))

        current_cart = get_hydrated_cart()

        # Check if item already exists
        existing = next((i for i in current_cart if str(
            i['product']['_id']) == product_id), None)
        if existing:
            existing['quantity'] += qty
        else:
            product = db.products.find_one({"_id": ObjectId(product_id)})
            if product:
                product['_id'] = str(product['_id'])
                current_cart.append({
                    "product": product,
                    "quantity": qty
                })

        save_cart_items(current_cart)
        # Recalculate total count
        total_count = sum(i['quantity'] for i in current_cart)
        return jsonify({"status": "success", "count": total_count})

    cart_items = get_hydrated_cart()
    cart_total = sum(i['total'] for i in cart_items)

    # Contextual recs based on cart items
    raw_products = [i['product'] for i in cart_items]
    recs = get_market_basket_recs(raw_products)

    return render_template('cart.html', cart=cart_items, total=cart_total, recommendations=recs)


@app.route('/checkout', methods=['POST'])
def checkout():
    # Similar hydration for checkout
    def get_hydrated_cart():
        if session.get('user_id'):
            user_cart = db.carts.find_one({"user_id": session['user_id']})
            raw_items = user_cart['items'] if user_cart else []
        else:
            raw_items = session.get('cart_items', [])

        hydrated = []
        for item in raw_items:
            product = db.products.find_one(
                {"_id": ObjectId(item['product_id'])})
            if product:
                qty = item['quantity']
                item_total = calculate_item_total(product, qty)
                hydrated.append({
                    "name": product['name'],
                    "quantity": qty,
                    "total": item_total
                })
        return hydrated

    items = get_hydrated_cart()
    if not items:
        return redirect(url_for('cart'))

    # Create Order
    order = {
        "user_id": session.get('user_id', 'guest'),
        "user_email": session.get('user_email', 'guest@example.com'),
        "order_items": items,
        "total": sum(i['total'] for i in items),
        "status": "Processing",
        "created_at": datetime.datetime.now(timezone.utc)
    }
    db.orders.insert_one(order)

    # Clear Cart
    if session.get('user_id'):
        db.carts.delete_one({"user_id": session['user_id']})
    else:
        session['cart_items'] = []

    # Convert ObjectId for template
    order['_id'] = str(order['_id'])

    return render_template('checkout_success.html', order=order)


@app.route('/api/admin/market-basket-stats')
def admin_market_basket_stats():
    if not is_admin():
        return jsonify({"error": "Unauthorized"}), 401

    rules = list(db.market_basket_analytics.find().sort("lift", -1).limit(10))
    # Transform for Chart.js
    data = {
        "labels": [f"{r['antecedent']} → {r['consequent']}" for r in rules],
        "lift": [r['lift'] for r in rules],
        "confidence": [r['confidence'] for r in rules]
    }
    return jsonify(data)


@app.route('/api/admin/download-market-basket')
def download_market_basket():
    if not is_admin():
        return "Unauthorized", 401

    rules = list(db.market_basket_analytics.find().sort("lift", -1))

    si = io.StringIO()
    cw = csv.writer(si)
    cw.writerow(['Antecedent', 'Consequent', 'Support',
                'Confidence', 'Lift', 'Frequency'])

    for r in rules:
        cw.writerow([
            r.get('antecedent'),
            r.get('consequent'),
            r.get('support'),
            r.get('confidence'),
            r.get('lift'),
            r.get('frequency')
        ])

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=market_basket_analysis.csv"
    output.headers["Content-type"] = "text/csv"
    return output


@app.route('/api/status')
def status():
    try:
        client.admin.command('ping')
        return jsonify({"status": "Online", "database": "Connected"})
    except:
        return jsonify({"status": "Online", "database": "Disconnected"}), 500


@app.route('/api/recommendations')
def get_batch_recs():
    """Returns mock data for the admin dashboard from 'batch services'."""
    return jsonify([
        {"id": 1, "name": "Sci-Fi Mega Bundle", "type": "Sequential Mining"},
        {"id": 2, "name": "Action Hero Set", "type": "Customer Similarity"},
        {"id": 3, "name": "Classic Drama Pack", "type": "Market Basket"}
    ])


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
