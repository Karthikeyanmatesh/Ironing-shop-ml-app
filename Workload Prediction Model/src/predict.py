
import pickle
import pandas as pd
from pathlib import Path

# Load the trained SARIMAX model
MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "models"
    / "sarimax_model.pkl"
)

with open(MODEL_PATH, "rb") as file:
    model_fit = pickle.load(file)


def predict_workload(
    day,
    festival,
    orders,
    clothes,
    pending,
    revenue
):
    # Validate the day
    valid_days = [
        "Monday", "Tuesday", "Wednesday", "Thursday",
        "Friday", "Saturday", "Sunday"
    ]

    if day not in valid_days:
        raise ValueError("Invalid day of week")

    # Create one-hot encoded day features
    input_data = pd.DataFrame({
        "Is_Festival_Period": [festival],
        "Total_Orders_Today": [orders],
        "Total_Clothes_Today": [clothes],
        "Pending_Orders_Carryover": [pending],
        "Total_Revenue_Today": [revenue],
        "Day_of_Week_Monday": [int(day == "Monday")],
        "Day_of_Week_Saturday": [int(day == "Saturday")],
        "Day_of_Week_Sunday": [int(day == "Sunday")],
        "Day_of_Week_Thursday": [int(day == "Thursday")],
        "Day_of_Week_Tuesday": [int(day == "Tuesday")],
        "Day_of_Week_Wednesday": [int(day == "Wednesday")]
    })
    input_data = input_data.astype(float)
    print("Input data:")
    print(input_data)
    print("\nInput dtypes:")
    print(input_data.dtypes)
    print("\nInput shape:", input_data.shape)
    print("Model exogenous shape:", model_fit.model.exog.shape)
    print("Model exogenous dtype:", model_fit.model.exog.dtype)
    print("Model exogenous names:", model_fit.model.exog_names)
    # Predict tomorrow's workload
    prediction = model_fit.forecast(
        steps=1,
        exog=input_data
    )

    predicted_workload = round(float(prediction.iloc[0]))

    return predicted_workload
