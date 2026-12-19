
from pathlib import Path
import sys

model_folder = (
    Path(__file__).resolve().parent
    / "Workload Prediction Model"
    / "src"
)

sys.path.insert(0, str(model_folder))

from predict import predict_workload

result = predict_workload(
    day="Monday",
    festival=0,
    orders=25,
    clothes=80,
    pending=5,
    revenue=2500.0
)

print("Predicted workload for tomorrow:", result, "orders")
