<img width="1453" height="838" alt="connection" src="https://github.com/user-attachments/assets/cc4c987c-4e4d-4dad-a9f9-c8ac0a5412b9" /># Ironing Shop App: ready-time and workload prediction

A Flask web app for a small ironing and laundry shop, built around two machine-learning models:

1. **Ready-time estimation**: predicts how long an order will take, so each customer gets an estimated ready time when they place it.
2. **Workload forecast**: predicts how many orders the shop will receive tomorrow, so the employee can plan ahead.

The web app (customer and employee pages, orders, payments) is the setting in which the models run. The models are the main part of the project.

## The models

### 1. Ready-time estimation (Random Forest)

**Task:** predict the hands-on processing time, in hours, for one order.

| | |
| --- | --- |
| Algorithm | Random Forest regressor (200 trees, max depth 20) |
| Data | 3,676 orders, `Estimation of Ready time/data/` |
| Target | `Actual_Iron_Time_Hours` |
| Inputs | order hour, day of week, number of clothes, number of heavy items, service type (Iron, Wash, Wash+Iron), clothes already waiting, orders already waiting |
| Split | 80% train, 20% test (`random_state=42`) |

**Held-out result** (same settings, trained on the 80% split and scored on the other 20%, 736 orders):

| Metric | Random Forest | Predict the average |
| --- | --- | --- |
| Mean absolute error | 0.14 hours (about 8 minutes) | 0.79 hours |
| RMSE | 0.18 hours | 0.95 hours |
| R² | 0.96 | n/a |

The model saved in `model/random_forest_model.pkl` is trained on the full dataset, so its own score on this data would be too optimistic. The figures above come from the held-out split.

**What matters most to the prediction:**

| Input | Influence |
| --- | --- |
| Number of clothes | 47.8% |
| Wash+Iron service | 19.7% |
| Clothes already waiting | 14.4% |
| Orders already waiting | 9.4% |
| Heavy items | 2.5% |
| Hour of day | 2.0% |

![Actual vs predicted ready time](Estimation%20of%20Ready%20time/model/Actual_vs_Predicted.png)
![Feature importance](Estimation%20of%20Ready%20time/model/Feature_Important_Analysis.png)

**What it does not predict:** drying time. The training target is the time spent doing the work, and no order in the data includes drying or waiting for pickup. The app therefore adds a fixed allowance after the model answers (`EXTRA_SERVICE_HOURS` in `app.py`: 0 hours for Iron, 24 for Wash and Wash+Iron):

```
ready time = order time + model hours + fixed drying hours
```

**Limits:** the training data covers orders of 1 to 15 clothes, so predictions stop increasing above 15 clothes and large orders are underestimated.

### 2. Workload forecast (SARIMAX)

**Task:** predict the number of orders tomorrow from today's activity.

| | |
| --- | --- |
| Algorithm | SARIMAX, order (1,1,0), seasonal order (0,0,1,7) |
| Data | 729 daily records, 2024-08-01 to 2026-07-30, `Workload Prediction Model/data/` |
| Target | `Workload_Tomorrow` |
| Inputs | day of week, festival period, orders today, clothes today, pending orders carried over, revenue today |
| Split | chronological: first 80% of days to train, last 20% (146 days) to test |

**Held-out result** (trained on the first 80% of days, forecasting the last 146, given each day's real inputs):

| Metric | SARIMAX | Predict the average |
| --- | --- | --- |
| Mean absolute error | 3.78 orders | 5.69 orders |
| RMSE | 4.67 orders | 7.46 orders |
| R² | 0.49 | -0.31 |

![Actual vs predicted workload](Workload%20Prediction%20Model/models/Actual%20vs%20Predicted%20Workload.png)

**Limits, important for a small shop:**

- The training data comes from a shop averaging about 26 orders a day (range 12 to 61). A shop with 3 to 10 orders a day is outside what the model has seen.
- In the app, the model is called with `forecast(steps=1)` for a single day, which continues from the end of the training data rather than from the shop's own recent history. The result stays around 35 to 38 orders for small shops and does not follow the live numbers.
- Retraining on the shop's own daily totals, or giving the model the shop's recent history, is the proper fix. Until then, treat the forecast as a demonstration.

## How the app uses the models

```
Customer places an order
   -> app counts clothes and orders already waiting (database)
   -> ready-time model returns processing hours
   -> app adds drying hours for Wash and Wash+Iron
   -> customer sees the estimated ready time

Employee opens the workload page
   -> app collects today's orders, clothes, pending orders and revenue
   -> workload model returns tomorrow's expected orders
```

## App features

- **Customers:** register, connect to a shop with a QR code or employee code, place orders with a live price estimate, track progress, pay and view receipts.
- **Employees:** see incoming orders with customer names and phone numbers, update order status, record payments, view a customer list, set prices and read the workload forecast.
- **Payments:** Cash, plus UPI and Card through a **simulated** checkout. No money moves. A real payment gateway needs a business account and is not included.

## Project structure

```
app.py                      Flask routes
database.py                 MySQL connection (reads .env)
iron_shop_db.sql            database schema
templates/, static/         pages and styles
Estimation of Ready time/   Random Forest: data, notebook, src, saved model
Workload Prediction Model/  SARIMAX: data, notebook, src, saved model
```

## Getting started

**You need:** Python 3.10 or newer and MySQL.

1. Clone the repository and open the folder.
2. Create and activate a virtual environment, then install the packages:

   ```
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```

3. Create the database and tables:

   ```
   mysql -u root -p < iron_shop_db.sql
   ```

4. Copy `.env.example` to `.env` and fill in your MySQL details. Never commit `.env`.
5. Start the app from the project folder and open http://127.0.0.1:5000:

   ```
   python app.py
   ```

The saved model files (`.pkl`) depend on the scikit-learn and statsmodels versions they were created with. If loading a model fails, install the versions you trained with.

## Retraining the models

Run the scripts from inside each model's `src` folder, for example `python train.py`. Each model has a notebook with the exploration and evaluation.

## Known limitations and next steps

- Both models were trained on datasets rather than real orders from this shop. Record the real ready time of each order and the daily order totals, then retrain.
- The queue counts all employees together. This is correct for one employee and needs a per-employee filter for several.
- The fixed drying allowance is the same for every order. After retraining on real ready times it can be dropped.
- Payments are simulated. Connecting a real gateway means replacing the marked block in `customer_checkout()` in `app.py`.
## App screenshots

### Customer

![Welcome page](screenshots/welcome_page.png)
![Customer login](screenshots/custlogin_page.png)
![Customer dashboard](screenshots/custdashboard.png)
![Connect to a shop](screenshots/connection.png)
![Place an order](screenshots/orderpage.png)
![Estimated ready time from the Random Forest model](screenshots/readytime_estimation.png)
![My orders](screenshots/myorder.png)

### Employee

![Employee dashboard](screenshots/employeedashboard.png)
![Tomorrow's workload forecast from the SARIMAX model](screenshots/workload.png)

