"""
SuperKart Sales Forecasting API
--------------------------------
Flask backend that serves the serialised scikit-learn pipeline
(superkart_model.joblib) for online (single) and batch inference.

Endpoints
    GET  /              health / service metadata
    GET  /v1/schema     expected input schema and accepted category values
    POST /v1/predict         single-record inference (JSON body)
    POST /v1/predictbatch    batch inference (multipart CSV upload, key = 'file')
"""

import io
import os
import logging

import joblib
import pandas as pd
from flask import Flask, request, jsonify

# ----------------------------------------------------------------- config
MODEL_PATH = os.getenv("MODEL_PATH", "superkart_model.joblib")
PORT = int(os.getenv("PORT", 7860))

FEATURES = [
    "Product_Weight",
    "Product_Sugar_Content",
    "Product_Allocated_Area",
    "Product_MRP",
    "Store_Size",
    "Store_Location_City_Type",
    "Store_Type",
    "Product_Id_char",
    "Store_Age_Years",
    "Product_Type_Category",
]

NUMERIC = ["Product_Weight", "Product_Allocated_Area", "Product_MRP", "Store_Age_Years"]

ALLOWED = {
    "Product_Sugar_Content": ["Low Sugar", "Regular", "No Sugar"],
    "Store_Size": ["Small", "Medium", "High"],
    "Store_Location_City_Type": ["Tier 1", "Tier 2", "Tier 3"],
    "Store_Type": ["Departmental Store", "Supermarket Type1",
                   "Supermarket Type2", "Supermarket Type3", "Food Mart"],
    "Product_Id_char": ["FD", "DR", "NC"],
    "Product_Type_Category": ["Perishables", "Non Perishables"],
}

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

superkart_api = Flask("SuperKart Sales Forecasting API")
model = joblib.load(MODEL_PATH)
logging.info("Model loaded from %s", MODEL_PATH)


# ----------------------------------------------------------------- helpers
def _validate(df: pd.DataFrame) -> pd.DataFrame:
    """Check columns, coerce numerics, return the frame in model column order."""
    missing = [c for c in FEATURES if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required column(s): {missing}")

    df = df[FEATURES].copy()

    for c in NUMERIC:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    bad = df[NUMERIC].isna().any(axis=1)
    if bad.any():
        raise ValueError(
            f"Non-numeric or missing values in numeric columns at row(s): "
            f"{df.index[bad].tolist()}"
        )

    # normalise the common 'reg' shorthand seen in the raw data
    df["Product_Sugar_Content"] = df["Product_Sugar_Content"].replace({"reg": "Regular"})
    return df


# ----------------------------------------------------------------- routes
@superkart_api.get("/")
def home():
    return jsonify({
        "service": "SuperKart Sales Forecasting API",
        "status": "running",
        "model": "Tuned Random Forest regression pipeline (scikit-learn)",
        "target": "Product_Store_Sales_Total",
        "endpoints": {
            "GET /": "health check",
            "GET /v1/schema": "expected input schema",
            "POST /v1/predict": "single-record inference (JSON)",
            "POST /v1/predictbatch": "batch inference (CSV file upload, key='file')",
        },
    })


@superkart_api.get("/v1/schema")
def schema():
    return jsonify({"required_features": FEATURES,
                    "numeric_features": NUMERIC,
                    "allowed_values": ALLOWED})


@superkart_api.post("/v1/predict")
def predict():
    """Online inference. Accepts a single JSON object of the 10 model features."""
    try:
        payload = request.get_json(force=True)
        if payload is None:
            return jsonify({"error": "Request body must be JSON."}), 400
        if isinstance(payload, list):
            return jsonify({"error": "Use /v1/predictbatch for multiple records."}), 400

        df = _validate(pd.DataFrame([payload]))
        prediction = float(model.predict(df)[0])

        return jsonify({
            "Predicted_Product_Store_Sales_Total": round(prediction, 2),
            "currency": "INR",
            "input": payload,
        })
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:                                   # noqa: BLE001
        logging.exception("prediction failed")
        return jsonify({"error": f"Prediction failed: {exc}"}), 500


@superkart_api.post("/v1/predictbatch")
def predict_batch():
    """Batch inference. Accepts a CSV file upload under the form key 'file'."""
    try:
        if "file" not in request.files:
            return jsonify({"error": "No file uploaded. Send a CSV under the key 'file'."}), 400

        uploaded = request.files["file"]
        raw = uploaded.read()
        if not raw:
            return jsonify({"error": "Uploaded file is empty."}), 400

        df = pd.read_csv(io.BytesIO(raw))
        clean = _validate(df)
        preds = model.predict(clean)

        output = df.copy()
        output["Predicted_Product_Store_Sales_Total"] = preds.round(2)

        return output["Predicted_Product_Store_Sales_Total"].to_json(orient="index")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:                                   # noqa: BLE001
        logging.exception("batch prediction failed")
        return jsonify({"error": f"Batch prediction failed: {exc}"}), 500


if __name__ == "__main__":
    superkart_api.run(host="0.0.0.0", port=PORT, debug=False)
