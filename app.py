from flask import Flask, render_template, request
import lib

app = Flask(__name__)

# Load and clean dataset once at startup
df_clean = lib.load_and_clean_data("amazon_products.csv")
categories_list = lib.get_categories(df_clean)
models_dict = lib.train_predictive_models(df_clean)


@app.route("/", methods=["GET", "POST"])
def dashboard():
    # --- Form Parameters & Filters ---
    selected_category = request.form.get("category", "All")
    min_rating = float(request.form.get("min_rating", 4.5))
    min_reviews = int(request.form.get("min_reviews", 50))
    max_bought = int(request.form.get("max_bought", 300))
    min_discount = float(request.form.get("min_discount", 0.0))
    min_price = float(request.form.get("min_price", 0.0))
    max_price = float(request.form.get("max_price", 1000.0))
    bestseller_filter = request.form.get("bestseller", "all")
    min_score = float(request.form.get("min_score", 0.0))
    top_k = int(request.form.get("top_k", 25))

    # --- Prescriptive Opportunity Scoring ---
    scored_df = lib.calculate_opportunity_score(
        df_clean, min_rating=min_rating
    )

    # --- Multi-Criteria Filtering Logic ---
    filtered_df = scored_df[
        (scored_df["stars"] >= min_rating)
        & (scored_df["reviews"] >= min_reviews)
        & (scored_df["boughtInLastMonth"] <= max_bought)
        & (scored_df["discount_pct"] >= min_discount)
        & (scored_df["price"] >= min_price)
        & (scored_df["price"] <= max_price)
        & (scored_df["opportunity_score"] >= min_score)
    ]

    # Category Filter
    if selected_category != "All":
        filtered_df = filtered_df[filtered_df["category"] == selected_category]

    # Best Seller Filter
    if bestseller_filter == "yes":
        filtered_df = filtered_df[filtered_df["isBestSeller"] == True]
    elif bestseller_filter == "no":
        filtered_df = filtered_df[filtered_df["isBestSeller"] == False]

    top_products = filtered_df.head(top_k).to_dict(orient="records")

    # --- Summary KPI Stats ---
    summary_stats = {
        "total_products": len(df_clean),
        "filtered_count": len(filtered_df),
        "avg_opportunity_score": (
            round(filtered_df["opportunity_score"].mean(), 1)
            if not filtered_df.empty
            else 0
        ),
        "avg_price": (
            round(filtered_df["price"].mean(), 2)
            if not filtered_df.empty
            else 0
        ),
    }

    # --- Visualization 1: Top 10 Categories by Revenue ---
    diag = lib.get_diagnostic_analysis(df_clean)
    top_cats = diag["category_summary"].head(10)
    cat_chart_data = {
        "labels": top_cats.index.tolist(),
        "data": top_cats["total_monthly_revenue"].round(2).tolist(),
    }

    # --- Visualization 2: Price vs. Sales Velocity Scatter Plot ---
    scatter_sample = filtered_df.head(150)
    scatter_data = [
        {
            "x": round(row["price"], 2),
            "y": int(row["boughtInLastMonth"]),
            "title": str(row["title"])[:35] + "...",
        }
        for _, row in scatter_sample.iterrows()
    ]

    # ML Sales Demand Simulator Handling
    prediction_result = None
    if request.method == "POST" and "predict_sales" in request.form:
        pred_price = float(request.form.get("pred_price", 29.99))
        pred_stars = float(request.form.get("pred_stars", 4.7))
        pred_reviews = int(request.form.get("pred_reviews", 500))
        pred_discount = float(request.form.get("pred_discount", 0.15))

        prediction_result = lib.predict_sales(
            models_dict["regression_model"],
            price=pred_price,
            stars=pred_stars,
            reviews=pred_reviews,
            discount_pct=pred_discount,
        )
        prediction_result = round(prediction_result, 1)

    return render_template(
        "index.html",
        summary=summary_stats,
        products=top_products,
        categories=categories_list,
        cat_chart=cat_chart_data,
        scatter_chart=scatter_data,
        prediction=prediction_result,
        form_data={
            "category": selected_category,
            "min_rating": min_rating,
            "min_reviews": min_reviews,
            "max_bought": max_bought,
            "min_discount": min_discount,
            "min_price": min_price,
            "max_price": max_price,
            "bestseller": bestseller_filter,
            "min_score": min_score,
            "top_k": top_k,
        },
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)