
import pickle
import pandas as pd
from pathlib import Path

# Locate the saved model relative to this file
MODEL_PATH = (
    Path(__file__).resolve().parent.parent
    / "model"
    / "random_forest_model.pkl"
)

with open(MODEL_PATH, "rb") as file:
    model = pickle.load(file)


def predict_ready_time(
    order_hour,
    no_of_clothes,
    heavy_item,
    pending_clothes,
    pending_order,
    service_type,
    day_of_week
):
    # Encode service type
    service_iron = 1 if service_type == "Iron" else 0
    service_wash = 1 if service_type == "Wash" else 0
    service_wash_iron = 1 if service_type == "Wash+Iron" else 0

    # Encode day of week
    day_friday = 1 if day_of_week == "Friday" else 0
    day_monday = 1 if day_of_week == "Monday" else 0
    day_saturday = 1 if day_of_week == "Saturday" else 0
    day_sunday = 1 if day_of_week == "Sunday" else 0
    day_thursday = 1 if day_of_week == "Thursday" else 0
    day_tuesday = 1 if day_of_week == "Tuesday" else 0
    day_wednesday = 1 if day_of_week == "Wednesday" else 0

    # Prepare features in the trained model's expected order
    input_data = pd.DataFrame([[
        order_hour,
        no_of_clothes,
        heavy_item,
        pending_clothes,
        pending_order,
        service_iron,
        service_wash,
        service_wash_iron,
        day_friday,
        day_monday,
        day_saturday,
        day_sunday,
        day_thursday,
        day_tuesday,
        day_wednesday
    ]], columns=model.feature_names_in_)

    # Return predicted processing time in hours
    prediction = model.predict(input_data)

    return float(prediction[0])
