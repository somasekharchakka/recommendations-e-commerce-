# 🛒 Fresh Mart — AI-Powered Smart Retail Recommendation Platform

An intelligent e-commerce web application that leverages **AI/ML-driven recommendation engines** to deliver personalized shopping experiences, increase basket sizes, and reduce cart abandonment. Built with **Flask**, **MongoDB**, and deployable via **Docker** & **Kubernetes (Minikube)**.

---

## ✨ Key Features

### 🛍️ Smart Shopping Experience
- **Product Catalog** — Browse 1,000+ FMCG products across 5 categories (Food, Beverages, Personal Care, Cleaning, Snacks)
- **Intelligent Search** — Jaccard similarity-based search ranking for relevant results
- **Product Details** — Detailed pages with reviews, ratings, specs, and bulk discount tiers
- **Cart & Checkout** — Full e-commerce flow with dynamic pricing and bulk discounts

### 🤖 AI Recommendation Engines (5 Batch Microservices)

| Service | Algorithm | What It Does |
|---|---|---|
| **Context Recommendation** | Multi-source scoring (TF-based) | Recommends products based on order history, cart items, and search queries |
| **Customer Similarity** | TF-IDF + Cosine Similarity | Finds users with similar purchase patterns — *"People like you also bought"* |
| **Market Basket Analysis** | Association Rules (Support / Confidence / Lift) | Discovers frequently bought-together items — *"Frequently bought together"* |
| **Sequential Mining** | N-gram pattern mining (Bigrams & Trigrams) | Predicts next purchases from order sequences — *"Based on your purchases"* |
| **Cart Abandonment Detection** | Time-threshold analysis | Identifies abandoned carts and calculates potential lost revenue |

### 📊 Admin Dashboard
- Market basket association rule visualizations (Chart.js)
- CSV export of analytics data
- Dedicated admin login and dashboard

### 👤 User Management
- Customer registration with demographics (name, age, gender, DOB, city, phone)
- Secure authentication with hashed passwords
- User profiles and order history

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      Kubernetes (Minikube)                   │
│                                                             │
│  ┌──────────────┐    ┌────────────────────────────────────┐ │
│  │  Flask App   │    │     Batch CronJobs (5 Services)    │ │
│  │  (2 replicas)│    │  • Cart Abandonment                │ │
│  │  Port: 5000  │    │  • Context Recommendation          │ │
│  │              │    │  • Customer Similarity              │ │
│  └──────┬───────┘    │  • Market Basket Analysis          │ │
│         │            │  • Sequential Mining                │ │
│         │            └──────────────┬─────────────────────┘ │
│         └─────────┬────────────────┘                        │
│                   ▼                                         │
│          ┌────────────────┐                                 │
│          │  MongoDB Atlas  │                                │
│          │  (retail_db)    │                                │
│          └────────────────┘                                 │
└─────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Backend** | Python 3.10, Flask, Gunicorn |
| **Database** | MongoDB Atlas (via PyMongo) |
| **ML/Data** | scikit-learn (TF-IDF, Cosine Similarity), Pandas |
| **Frontend** | Jinja2 Templates, HTML5, CSS3 |
| **Auth** | Werkzeug (password hashing), Flask-Session |
| **Containerization** | Docker, Docker Compose |
| **Orchestration** | Kubernetes (Minikube), CronJobs |

---

## 📁 Project Structure

```
├── app.py                     # Main Flask application (routes, logic)
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Container image definition
├── docker-compose.yml         # Multi-service orchestration
├── .env                       # Environment variables (MongoDB URI)
│
├── services/                  # AI/ML Batch Microservices
│   ├── cart_abandonment.py
│   ├── context_recommendation.py
│   ├── customer_similarity.py
│   ├── market_basket.py
│   └── sequential_mining.py
│
├── templates/                 # Jinja2 HTML Templates
│   ├── base.html              # Base layout
│   ├── shop.html              # Homepage / product listing
│   ├── product_details.html   # Product detail page
│   ├── cart.html              # Shopping cart
│   ├── checkout_success.html  # Order confirmation
│   ├── dashboard.html         # Admin analytics dashboard
│   ├── login.html             # Login page
│   ├── signup.html            # Registration page
│   ├── profile.html           # User profile
│   ├── orders.html            # Order history
│   └── search_results.html    # Search results
│
├── static/
│   ├── style.css              # Application styles
│   └── assets/                # Static images & assets
│
├── k8s/                       # Kubernetes Manifests
│   ├── retail-app-deployment.yaml
│   ├── retail-app-service.yaml
│   ├── configmap.yaml
│   ├── cronjob-cart-abandonment.yaml
│   ├── cronjob-context-recommendation.yaml
│   ├── cronjob-customer-similarity.yaml
│   ├── cronjob-market-basket.yaml
│   └── cronjob-sequential-mining.yaml
│
├── seed_db.py                 # Seeds 1,000 products + reviews + users
├── seed_activity.py           # Seeds 1,000 users, 500 carts, 700 orders
├── migrate_orders.py          # Order data migration utility
├── migrate_reviews.py         # Review data migration utility
└── test_checkout.py           # Checkout flow tests
```

---

## 🚀 Getting Started

### Prerequisites

- **Docker Desktop** installed and running
- **Minikube** installed (for Kubernetes deployment)
- **Python 3.10+** (for local development)

### Option 1: Kubernetes Deployment (Recommended)

```bash
# 1. Open Docker Desktop

# 2. Build the Docker image
docker build -t retail-app:latest .

# 3. Start Minikube
minikube start --driver=docker

# 4. Deploy to Kubernetes
kubectl apply -f k8s/

# 5. Access the application
minikube service retail-app
```

### Option 2: Docker Compose

```bash
# Start all services (app + 5 recommendation engines)
docker-compose up --build
```

The app will be available at **http://localhost:5000**

### Option 3: Local Development

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up environment variables
#    Create a .env file with your MongoDB URI:
#    MONGODB_URI=mongodb+srv://<your-connection-string>

# 3. Seed the database
python seed_db.py          # Seeds products, reviews, and admin/customer users
python seed_activity.py    # Seeds 1,000 users, 500 carts, 700 orders

# 4. Run batch recommendation services
python services/market_basket.py
python services/context_recommendation.py
python services/customer_similarity.py
python services/sequential_mining.py
python services/cart_abandonment.py

# 5. Start the app
python app.py
```

---

## 🔑 Default Credentials

| Role | Email | Password |
|---|---|---|
| **Admin** | `admin@freshmart.ai` | `admin123#` |
| **Customer** | `user@example.com` | `user123` |

> **Admin Dashboard**: Navigate to `/admin/login` to access the analytics dashboard.

---

## 📡 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Homepage with product listings & recommendations |
| `GET` | `/search?q=<query>` | Search products |
| `GET` | `/product/<id>` | Product detail page |
| `GET/POST` | `/cart` | View / add to cart |
| `POST` | `/checkout` | Place an order |
| `GET/POST` | `/signup` | User registration |
| `GET/POST` | `/login` | Customer login |
| `GET/POST` | `/admin/login` | Admin login |
| `GET` | `/admin/dashboard` | Admin analytics dashboard |
| `GET` | `/profile` | User profile |
| `GET` | `/orders` | Order history |
| `GET` | `/api/status` | Health check (DB connectivity) |
| `GET` | `/api/recommendations` | Mock batch recommendation data |
| `GET` | `/api/admin/market-basket-stats` | Market basket chart data (admin) |
| `GET` | `/api/admin/download-market-basket` | Export rules as CSV (admin) |

---

## 🗄️ MongoDB Collections

| Collection | Purpose |
|---|---|
| `products` | Product catalog (1,000 items) |
| `reviews` | Product reviews & ratings |
| `users` | Customer & admin accounts |
| `orders` | Order history |
| `carts` | Active shopping carts |
| `searches` | Search query logs |
| `market_basket_analytics` | Association rules (Lift, Confidence, Support) |
| `contextual_recs` | Per-user personalized recommendations |
| `customer_similarities` | User similarity profiles (TF-IDF) |
| `sequential_patterns` | Purchase sequence patterns (N-grams) |
| `cart_abandonment_events` | Detected abandoned carts |

---

## 📜 License

This project is for educational and demonstration purposes.
