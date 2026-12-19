from preprocessing import x,y,x_train,x_test,y_train,y_test
from statsmodels.tsa.statespace.sarimax import SARIMAX
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from statsmodels.graphics.tsaplots import plot_acf
from statsmodels.stats.diagnostic import acorr_ljungbox
import matplotlib.pyplot as plt
import numpy as np

#Define the SARIMAX model
model=SARIMAX( y_train,
    exog=x_train,
    order=(1,1,0),
    seasonal_order=(0,0,1,7))
    
#fit the Sarimax model
model_fit=model.fit()
print(model_fit.summary())

#make prediction on test data
pred=model_fit.predict(start=len(y_train),end=len(y_train)+len(y_test)-1,exog=x_test)
print("Predictions: ",pred)

#Evaluation of the predictions
mae=mean_absolute_error(y_test,pred)
rmse=np.sqrt(mean_squared_error(y_test,pred))
r2=r2_score(y_test,pred)

print("MAE: ",mae)
print("RMSE: ",rmse)
print("R2 Score: ",r2)

# Calculate residuals
residuals = y_test - pred

# Plot residuals
plt.figure(figsize=(12, 5))
plt.plot(residuals)
plt.axhline(0)
plt.title("Residuals of SARIMAX Model")
plt.xlabel("Date")
plt.ylabel("Residual")
plt.show()

# ACF of residuals
plot_acf(residuals, lags=30)

plt.title("ACF of Residuals")
plt.show()

#statistical test
result = acorr_ljungbox(residuals, lags=[1, 7, 14], return_df=True)

print(result)

# Plot actual workload and predicted workload
plt.figure(figsize=(12, 5))

# Plot the actual workload values from the test data
plt.plot(y_test.values, label="Actual")

# Plot the workload values predicted by the SARIMAX model
plt.plot(pred.values, label="Predicted")
plt.title("Actual vs Predicted Workload")
plt.xlabel("Test Days")
plt.ylabel("Workload")
plt.legend()
plt.show()