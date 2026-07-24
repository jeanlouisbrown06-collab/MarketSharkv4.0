import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import StandardScaler


# =====================================================================
# 1. DATA LOADING & CLEANING
# =====================================================================
def load_and_clean_data(file_path: str = "amazon_products.csv") -> pd.DataFrame:
    """Loads raw Amazon CSV data, casts data types, handles null values,
    and engineers essential numeric features.
    """
    df = pd.read_csv(file_path)

    # Convert numeric columns safely
    numeric_cols = [
        "stars",
        "reviews",
        "price",
        "listPrice",
        "boughtInLastMonth",
        "est_monthly_revenue",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Clean text fields & string columns
    if "title" in df.columns:
        df["title"] = df["title"].astype(str).str.strip()
    if "category" in df.columns:
        df["category"] = df["category"].astype(str).str.strip()
    else:
        df["category"] = "Uncategorized"

    if "asin" not in df.columns:
        df["asin"] = df.index.astype(str)
    else:
        df["asin"] = df["asin"].astype(str)

    if "productURL" not in df.columns:
        df["productURL"] = "#"
    else:
        df["productURL"] = df["productURL"].fillna("#")

    if "isBestSeller" in df.columns:
        df["isBestSeller"] = (
            df["isBestSeller"].astype(str).str.lower().isin(["true", "1", "yes"])
        )
    else:
        df["isBestSeller"] = False

    # Feature Engineering: Discount Percentage
    if "listPrice" in df.columns and "price" in df.columns:
        df["discount_amount"] = np.maximum(0, df["listPrice"] - df["price"])
        df["discount_pct"] = np.where(
            (df["listPrice"] > df["price"]) & (df["listPrice"] > 0),
            (df["listPrice"] - df["price"]) / df["listPrice"],
            0.0,
        )
    else:
        df["discount_amount"] = 0.0
        df["discount_pct"] = 0.0

    # Feature Engineering: Recalculate Monthly Revenue
    if "price" in df.columns and "boughtInLastMonth" in df.columns:
        df["est_monthly_revenue"] = df["price"] * df["boughtInLastMonth"]

    return df


def get_categories(df: pd.DataFrame) -> list:
    """Returns a sorted list of unique categories."""
    categories = sorted(df["category"].dropna().unique().tolist())
    return [c for c in categories if c.strip()]


# =====================================================================
# 2. DIAGNOSTIC ANALYSIS
# =====================================================================
def get_diagnostic_analysis(df: pd.DataFrame) -> dict:
    """Performs category-level aggregations and feature correlation matrix."""
    category_summary = (
        df.groupby("category")
        .agg(
            product_count=("title", "count"),
            avg_price=("price", "mean"),
            avg_rating=("stars", "mean"),
            avg_reviews=("reviews", "mean"),
            total_monthly_sales=("boughtInLastMonth", "sum"),
            total_monthly_revenue=("est_monthly_revenue", "sum"),
        )
        .sort_values(by="total_monthly_revenue", ascending=False)
    )

    return {
        "category_summary": category_summary,
    }


# =====================================================================
# 3. PREDICTIVE MODELS
# =====================================================================
def train_predictive_models(df: pd.DataFrame, n_clusters: int = 4) -> dict:
    """Trains a Linear Regression model predicting sales velocity."""
    X = df[["price", "stars", "reviews", "discount_pct"]]
    y = df["boughtInLastMonth"]

    reg_model = LinearRegression()
    reg_model.fit(X, y)

    return {
        "regression_model": reg_model,
    }


def predict_sales(
    model: LinearRegression,
    price: float,
    stars: float,
    reviews: int,
    discount_pct: float,
) -> float:
    """Uses trained regression model to predict sales for custom parameters."""
    features = np.array([[price, stars, reviews, discount_pct]])
    prediction = model.predict(features)[0]
    return max(0.0, float(prediction))


# =====================================================================
# 4. PRESCRIPTIVE OPTIMIZATION & PRODUCT OPPORTUNITY SCORING
# =====================================================================
def calculate_opportunity_score(
    df: pd.DataFrame,
    min_rating: float = 4.5,
    weights: dict = None,
) -> pd.DataFrame:
    """Calculates a custom 0-100 Product Opportunity Score designed to highlight
    high potential products.
    """
    if weights is None:
        weights = {
            "rating": 0.25,
            "discount": 0.25,
            "reviews": 0.25,
            "low_sales": 0.25,
        }

    scored_df = df.copy()

    # Component 1: Rating Score
    rating_score = np.where(
        scored_df["stars"] >= min_rating,
        1.0,
        scored_df["stars"] / max(min_rating, 0.1),
    )

    # Component 2: Discount Score
    discount_score = np.clip(scored_df["discount_pct"] / 0.50, 0, 1.0)

    # Component 3: Review Percentile
    review_score = np.log1p(scored_df["reviews"]).rank(pct=True).fillna(0)

    # Component 4: Low Sales Inverted Score
    sales_percentile = scored_df["boughtInLastMonth"].rank(pct=True).fillna(0)
    low_sales_score = 1.0 - sales_percentile

    # Aggregate weighted sum scaled to [0, 100]
    total_score = 100 * (
        weights["rating"] * rating_score
        + weights["discount"] * discount_score
        + weights["reviews"] * review_score
        + weights["low_sales"] * low_sales_score
    )

    scored_df["opportunity_score"] = np.round(total_score, 1)
    return scored_df.sort_values(by="opportunity_score", ascending=False)