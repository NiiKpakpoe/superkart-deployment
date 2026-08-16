# SuperKart Sales Forecasting - Containerised Deployment

Predicts `Product_Store_Sales_Total`: the revenue a given product generates in a given
store over the forecast quarter. A Flask API serves the serialised scikit-learn pipeline;
a Streamlit app provides the user interface. Both run as separate Docker containers on a
shared Docker network inside a GitHub Codespace.

## Repository layout

```
superkart-deployment/
├── backend_files/
│   ├── app.py                     Flask API (/v1/predict, /v1/predictbatch)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── superkart_model.joblib     serialised pipeline (6.8 MB)
├── frontend_files/
│   ├── app.py                     Streamlit UI (single + batch inference)
│   ├── requirements.txt
│   └── Dockerfile
├── docker-compose.yml             one-command startup for both containers
├── Batch_Data_SuperKart.csv       sample batch input
└── README.md
```

## Model

| Item | Value |
|---|---|
| Algorithm | Random Forest regressor inside a scikit-learn `Pipeline` |
| Preprocessing | `StandardScaler` on 4 numeric features, `OneHotEncoder(drop='first', handle_unknown='ignore')` on 6 categorical features |
| Hyperparameters | `n_estimators=200, max_features=0.6, min_samples_leaf=5` |
| Test R² | 0.930 |
| Test RMSE | 282.33 |
| Test MAE | 115.05 |
| Test MAPE | 4.37% |

## Features expected by the API

`Product_Weight`, `Product_Sugar_Content`, `Product_Allocated_Area`, `Product_MRP`,
`Store_Size`, `Store_Location_City_Type`, `Store_Type`, `Product_Id_char`,
`Store_Age_Years`, `Product_Type_Category`

`Store_Age_Years` is derived as `2025 - Store_Establishment_Year`.

## Run it (GitHub Codespaces)

```bash
docker network create superkart-net

docker build -t superkart-backend ./backend_files
docker run -d --name superkart-backend --network superkart-net -p 7860:7860 superkart-backend

docker build -t superkart-frontend ./frontend_files
docker run -d --name superkart-frontend --network superkart-net -p 8501:8501 \
  -e BACKEND_URL=http://superkart-backend:7860 superkart-frontend
```

Or, equivalently:

```bash
docker compose up -d --build
```

Then set ports **7860** and **8501** to **Public** in the Codespaces *Ports* tab.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | health check and service metadata |
| GET | `/v1/schema` | required features and accepted category values |
| POST | `/v1/predict` | single-record inference, JSON body |
| POST | `/v1/predictbatch` | batch inference, multipart CSV upload under key `file` |

Single request:

```bash
curl -X POST https://<codespace>-7860.app.github.dev/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"Product_Weight":12.66,"Product_Sugar_Content":"Low Sugar","Product_Allocated_Area":0.027,
       "Product_MRP":117.08,"Store_Size":"Medium","Store_Location_City_Type":"Tier 2",
       "Store_Type":"Supermarket Type2","Product_Id_char":"FD","Store_Age_Years":16,
       "Product_Type_Category":"Non Perishables"}'
```

Batch request:

```bash
curl -X POST https://<codespace>-7860.app.github.dev/v1/predictbatch \
  -F "file=@Batch_Data_SuperKart.csv"
```
