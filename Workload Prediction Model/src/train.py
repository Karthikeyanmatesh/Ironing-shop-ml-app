from preprocessing import x,y;
from statsmodels.tsa.statespace.sarimax import SARIMAX
import pickle

#define the SARIMAX MODEL
model=SARIMAX(y,exog=x,order=(1,1,0),seasonal_order=(0,0,1,7))

#Train model
model_fit=model.fit()

# Display the final model summary
print(model_fit.summary())



# Save the trained SARIMAX model
with open("sarimax_model.pkl", "wb") as file:
    pickle.dump(model_fit, file)

print("SARIMAX model saved successfully.")