# SuperKart — GitHub Codespaces Deployment Guide

Everything below has been tested. Follow it top to bottom and you will have a running Flask API, a running Streamlit app, forwarded public URLs, and the screenshots your submission needs.

Estimated time: 25–35 minutes, most of it waiting on Docker builds.

---

## 0. What you are deploying

| Container | Image | Port | Role |
|---|---|---|---|
| `superkart-backend` | `superkart-backend` | 7860 | Flask + gunicorn, serves `superkart_model.joblib` |
| `superkart-frontend` | `superkart-frontend` | 8501 | Streamlit UI, calls the backend by container name |

They talk to each other over a user-defined Docker network called `superkart-net`. Inside that network the frontend reaches the backend at `http://superkart-backend:7860` — **not** `localhost`, which inside a container means the container itself.

---

## 1. Create the GitHub repository

1. Go to github.com → **New repository**.
2. Name it `superkart-deployment`. Public or private both work. Do **not** add a README (you already have one).
3. Create it and leave the page open — you need the URL.

## 2. Upload the deployment files

Unzip `superkart-deployment.zip`. You should have:

```
backend_files/    app.py, requirements.txt, Dockerfile, superkart_model.joblib
frontend_files/   app.py, requirements.txt, Dockerfile
docker-compose.yml
Batch_Data_SuperKart.csv
README.md
```

**Easiest route — the web interface.** On the empty repo page click **uploading an existing file**, drag in both folders and the loose files, commit to `main`.

**Or from a terminal:**

```bash
cd superkart-deployment
git init
git add .
git commit -m "SuperKart containerised deployment"
git branch -M main
git remote add origin https://github.com/<your-username>/superkart-deployment.git
git push -u origin main
```

If prompted for a password, use a **Personal Access Token** with `repo` scope (Settings → Developer settings → Personal access tokens), not your GitHub password.

> The model artefact is 6.8 MB, comfortably under GitHub's 100 MB per-file limit. This was a deliberate modelling decision — see section 9.

## 3. Open a Codespace

On the repo page: **Code** → **Codespaces** tab → **Create codespace on main**.

Wait for the browser VS Code editor to finish loading. Docker is already installed in the Codespace; you do not need to install anything.

Confirm it:

```bash
docker --version
```

## 4. Build and run both containers

In the Codespace terminal (Terminal → New Terminal), run these in order:

```bash
# 1. the shared network
docker network create superkart-net

# 2. the backend
docker build -t superkart-backend ./backend_files
docker run -d --name superkart-backend --network superkart-net -p 7860:7860 superkart-backend

# 3. the frontend
docker build -t superkart-frontend ./frontend_files
docker run -d --name superkart-frontend --network superkart-net -p 8501:8501 \
  -e BACKEND_URL=http://superkart-backend:7860 superkart-frontend

# 4. confirm both are up
docker ps
```

`docker ps` must show **two** containers with status `Up`. If either is missing:

```bash
docker logs superkart-backend
docker logs superkart-frontend
```

**One-command alternative** (does exactly the same thing):

```bash
docker compose up -d --build
docker compose ps
```

### Smoke test from inside the Codespace

```bash
curl http://localhost:7860/
curl -X POST http://localhost:7860/v1/predict \
  -H "Content-Type: application/json" \
  -d '{"Product_Weight":12.66,"Product_Sugar_Content":"Low Sugar","Product_Allocated_Area":0.027,"Product_MRP":117.08,"Store_Size":"Medium","Store_Location_City_Type":"Tier 2","Store_Type":"Supermarket Type2","Product_Id_char":"FD","Store_Age_Years":16,"Product_Type_Category":"Non Perishables"}'
```

Expected: `{"Predicted_Product_Store_Sales_Total":2901.55,"currency":"INR","input":{...}}`

And the batch endpoint:

```bash
curl -X POST http://localhost:7860/v1/predictbatch -F "file=@Batch_Data_SuperKart.csv"
```

Expected: `{"0":4280.15,"1":2902.36,"2":3955.32,"3":2027.42,"4":4124.92,"5":5183.08,"6":2761.52,"7":2656.8,"8":4538.1,"9":3178.67}`

## 5. Make the ports public

Open the **PORTS** tab (next to TERMINAL at the bottom).

1. You should see 7860 and 8501 listed. If not, click **Add Port** and add them.
2. Right-click each → **Port Visibility** → **Public**.
3. Copy both forwarded URLs. They look like:
   - `https://<codespace-name>-7860.app.github.dev`
   - `https://<codespace-name>-8501.app.github.dev`

**Port 7860 must be Public**, otherwise your Colab notebook gets an HTML login page instead of JSON, and `response.json()` fails.

## 6. Test the deployed app

Open the **8501** URL in a browser. You should see the SuperKart interface.

1. **Sidebar** → click **Check API health**. A green `200 - API reachable` confirms the two containers are talking over the Docker network.
2. **Single prediction tab** → leave the defaults → **Predict sales** → a predicted figure appears.
3. **Batch prediction tab** → upload `Batch_Data_SuperKart.csv` → **Run batch prediction** → a table of 10 predictions, three summary metrics, a bar chart and a download button.

## 7. Run the inference cells in the notebook

In the notebook's **Inferencing using Flask API** section, replace the URL line with your own forwarded URL:

```python
model_root_url = "https://<your-codespace-name>-7860.app.github.dev"   # no trailing slash
```

Then run the health check, online inference and batch inference cells. All three should return `200`.

## 8. Screenshots to capture for your submission

Take these eight. They cover every claim the rubric asks you to evidence.

| # | Screenshot | What it proves |
|---|---|---|
| 1 | Codespace terminal after `docker ps`, both containers `Up` | Both containers deployed |
| 2 | PORTS tab showing 7860 and 8501 set to **Public**, URLs visible | Forwarded URLs accessible |
| 3 | Browser at the **7860** root URL showing the API health JSON | Flask API deployed and reachable |
| 4 | Streamlit app home page at the **8501** URL | Streamlit app deployed |
| 5 | Streamlit sidebar health check returning `200 - API reachable` | Frontend–backend connectivity |
| 6 | Streamlit **single prediction** with a returned figure | Online inference works |
| 7 | Streamlit **batch prediction** with the 10-row result table | Batch inference works |
| 8 | Notebook cells showing `<Response [200]>` and the JSON for both endpoints | Inference via the API from the notebook |

In your submission document, paste both forwarded URLs in full alongside the screenshots.

## 9. Notes the reviewer will look for

**Why the model artefact is 6.8 MB and not 244 MB.** The CV-optimal Random Forest (`min_samples_leaf=1`, 400 trees) serialises to 244 MB, which GitHub refuses to accept. Setting `min_samples_leaf=5` with 200 trees costs 2.4 RMSE (279.97 → 282.33, under 1%) and cuts the artefact 36×, while also closing most of the overfitting gap (train R² 0.990 → 0.954). That trade is stated explicitly in the notebook.

**Why versions are pinned.** A pickled scikit-learn estimator is only guaranteed to load under the version that wrote it. `requirements.txt` pins `scikit-learn==1.6.1`, `numpy==2.0.2`, `pandas==2.2.2` — the exact versions used in training.

**Why gunicorn and not `flask run`.** Flask's development server is single-threaded and not intended for production. Two gunicorn workers with a 120-second timeout handle concurrent requests and large batch uploads.

**Why `handle_unknown="ignore"`.** `Batch_Data_SuperKart.csv` contains `Supermarket Type3`, a store type absent from the training data. The encoder is configured to ignore unseen categories, so the API returns a prediction instead of a 500. Treat that particular prediction as indicative — it is an extrapolation.

## 10. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `docker: Error response from daemon: Conflict. The container name is already in use` | Container already exists | `docker rm -f superkart-backend superkart-frontend` and rerun |
| Streamlit shows "Cannot reach the API" | Frontend not on the network, or wrong URL | Confirm both containers are on `superkart-net` (`docker network inspect superkart-net`) and that `BACKEND_URL=http://superkart-backend:7860` |
| Notebook returns HTML instead of JSON | Port 7860 is Private | Set it to Public in the PORTS tab |
| `JSONDecodeError` in the notebook | Same as above, or a trailing slash on `model_root_url` | Remove the trailing slash |
| Backend container exits immediately | Model file missing from `backend_files/` | Confirm `superkart_model.joblib` was committed, rebuild |
| `413` or a timeout on a large batch CSV | Upload larger than the worker timeout | Split the CSV, or raise `--timeout` in the Dockerfile CMD |
| Codespace stopped overnight | Codespaces idle-timeout | Restart it, then rerun the `docker run` commands in section 4 — take fresh screenshots, the URL changes |

## 11. Shutting down

```bash
docker rm -f superkart-backend superkart-frontend
docker network rm superkart-net
```

Then stop the Codespace from the repository's Codespaces menu so it stops consuming your free hours.
