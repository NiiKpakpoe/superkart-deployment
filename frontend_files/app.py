"""
SuperKart Sales Forecasting - Streamlit frontend.

Talks to the Flask backend over the shared Docker network.
Set BACKEND_URL as an environment variable when running the container, e.g.
    -e BACKEND_URL=http://superkart-backend:7860
"""

import io
import os

import pandas as pd
import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://superkart-backend:7860").rstrip("/")
PREDICT_URL = f"{BACKEND_URL}/v1/predict"
BATCH_URL = f"{BACKEND_URL}/v1/predictbatch"

REQUIRED_COLUMNS = [
    "Product_Weight", "Product_Sugar_Content", "Product_Allocated_Area",
    "Product_MRP", "Store_Size", "Store_Location_City_Type", "Store_Type",
    "Product_Id_char", "Store_Age_Years", "Product_Type_Category",
]

st.set_page_config(page_title="SuperKart Sales Forecasting",
                   page_icon="🛒", layout="wide")

st.title("🛒 SuperKart Sales Forecasting")
st.markdown(
    "Predicts **Product_Store_Sales_Total** - the revenue a given product is "
    "expected to generate in a given store over the forecast quarter."
)

with st.sidebar:
    st.header("Backend")
    st.code(BACKEND_URL, language="text")
    if st.button("Check API health"):
        try:
            r = requests.get(BACKEND_URL + "/", timeout=10)
            st.success(f"{r.status_code} - API reachable")
            st.json(r.json())
        except Exception as exc:                               # noqa: BLE001
            st.error(f"Cannot reach the API: {exc}")
    st.divider()
    st.caption(
        "Model: tuned Random Forest pipeline (StandardScaler + OneHotEncoder).\n\n"
        "Test set: R² 0.930, RMSE 282.33, MAPE 4.37%."
    )

tab_single, tab_batch = st.tabs(["Single prediction", "Batch prediction"])

# --------------------------------------------------------------- single
with tab_single:
    st.subheader("Online inference")
    with st.form("single_form"):
        c1, c2, c3 = st.columns(3)
        with c1:
            product_weight = st.number_input("Product weight (kg)", 1.0, 40.0, 12.66, 0.01)
            product_mrp = st.number_input("Product MRP (₹)", 10.0, 400.0, 117.08, 0.01)
            allocated_area = st.number_input("Product allocated area (ratio)",
                                             0.001, 1.0, 0.027, 0.001, format="%.3f")
        with c2:
            sugar = st.selectbox("Product sugar content", ["Low Sugar", "Regular", "No Sugar"])
            id_char = st.selectbox("Product ID prefix",
                                   ["FD", "DR", "NC"],
                                   help="FD = Food, DR = Drinks, NC = Non-Consumable")
            type_category = st.selectbox("Product type category",
                                         ["Perishables", "Non Perishables"])
        with c3:
            store_size = st.selectbox("Store size", ["Small", "Medium", "High"], index=1)
            city_type = st.selectbox("Store location city type", ["Tier 1", "Tier 2", "Tier 3"], index=1)
            store_type = st.selectbox("Store type",
                                      ["Departmental Store", "Supermarket Type1",
                                       "Supermarket Type2", "Supermarket Type3", "Food Mart"],
                                      index=2)
            store_age = st.number_input("Store age (years)", 0, 80, 16, 1)

        submitted = st.form_submit_button("Predict sales", type="primary")

    if submitted:
        payload = {
            "Product_Weight": product_weight,
            "Product_Sugar_Content": sugar,
            "Product_Allocated_Area": allocated_area,
            "Product_MRP": product_mrp,
            "Store_Size": store_size,
            "Store_Location_City_Type": city_type,
            "Store_Type": store_type,
            "Product_Id_char": id_char,
            "Store_Age_Years": store_age,
            "Product_Type_Category": type_category,
        }
        try:
            r = requests.post(PREDICT_URL, json=payload, timeout=60)
            if r.status_code == 200:
                body = r.json()
                st.metric("Predicted sales for this product-store pair",
                          f"₹ {body['Predicted_Product_Store_Sales_Total']:,.2f}")
                with st.expander("Raw API response"):
                    st.json(body)
            else:
                st.error(f"API returned {r.status_code}: {r.text}")
        except Exception as exc:                               # noqa: BLE001
            st.error(f"Request failed: {exc}")

# --------------------------------------------------------------- batch
with tab_batch:
    st.subheader("Batch inference")
    st.write("Upload a CSV containing these columns:")
    st.code(", ".join(REQUIRED_COLUMNS), language="text")

    uploaded = st.file_uploader("Choose a CSV file", type=["csv"])
    if uploaded is not None:
        raw_bytes = uploaded.getvalue()
        preview = pd.read_csv(io.BytesIO(raw_bytes))
        st.write(f"Preview - {preview.shape[0]} rows, {preview.shape[1]} columns")
        st.dataframe(preview.head(10), use_container_width=True)

        missing = [c for c in REQUIRED_COLUMNS if c not in preview.columns]
        if missing:
            st.error(f"Missing required column(s): {missing}")
        elif st.button("Run batch prediction", type="primary"):
            try:
                r = requests.post(BATCH_URL, files={"file": raw_bytes}, timeout=180)
                if r.status_code == 200:
                    preds = pd.Series(r.json()).astype(float)
                    preds.index = preds.index.astype(int)
                    result = preview.copy()
                    result["Predicted_Product_Store_Sales_Total"] = preds.sort_index().values
                    st.success(f"{len(result)} predictions returned")
                    st.dataframe(result, use_container_width=True)

                    m1, m2, m3 = st.columns(3)
                    m1.metric("Total forecast revenue",
                              f"₹ {result['Predicted_Product_Store_Sales_Total'].sum():,.0f}")
                    m2.metric("Mean per record",
                              f"₹ {result['Predicted_Product_Store_Sales_Total'].mean():,.2f}")
                    m3.metric("Highest single forecast",
                              f"₹ {result['Predicted_Product_Store_Sales_Total'].max():,.2f}")

                    st.bar_chart(result["Predicted_Product_Store_Sales_Total"])
                    st.download_button(
                        "Download predictions as CSV",
                        result.to_csv(index=False).encode("utf-8"),
                        "superkart_predictions.csv",
                        "text/csv",
                    )
                else:
                    st.error(f"API returned {r.status_code}: {r.text}")
            except Exception as exc:                           # noqa: BLE001
                st.error(f"Request failed: {exc}")
