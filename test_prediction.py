
from pathlib import Path
import sys

model_folder = (
    Path(__file__).resolve().parent
    / "Estimation of Ready time"
    / "src"
)

sys.path.insert(0, str(model_folder))

from predict import predict_ready_time

predicted_hours = predict_ready_time(
    order_hour=10,
    no_of_clothes=5,
    heavy_item=0,
    pending_clothes=10,
    pending_order=2,
    service_type="Iron",
    day_of_week="Monday"
)

print("Predicted ready time:", predicted_hours, "hours")
