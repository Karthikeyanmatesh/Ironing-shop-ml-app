from preprocess import x,y,x_test,x_train,y_test,y_train
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error,mean_absolute_error,r2_score
from sklearn.model_selection import GridSearchCV
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

#Define the model
model=RandomForestRegressor(n_estimators=100,random_state=42)

#Train the model
model.fit(x_train,y_train)

# Make predictions on the test data
y_pred = model.predict(x_test)
print("Predictions:")
print(y_pred)

# Calculate evaluation metrics
mae = mean_absolute_error(y_test, y_pred)
mse = mean_squared_error(y_test, y_pred)
rmse = np.sqrt(mse)
r2 = r2_score(y_test, y_pred)
print("MAE:", mae)
print("MSE:", mse)
print("RMSE:", rmse)
print("R² Score:", r2)

# Feature importance analysis
importances = pd.Series(
    model.feature_importances_,
    index=x_train.columns
)

importances.sort_values(ascending=False).plot(kind='bar')
plt.title("Feature Importance")
plt.xlabel("Features")
plt.ylabel("Importance Score")
plt.show()

# Drop near-zero features and compare performance
low_importance_features = ['Day_of_Week_Tuesday', 'Day_of_Week_Monday',
                             'Day_of_Week_Wednesday', 'Day_of_Week_Thursday',
                             'Day_of_Week_Friday', 'Day_of_Week_Sunday',
                             'Service_type_Wash', 'Service_type_Wash+Iron',
                             'Service_type_Iron']

X_train_reduced = x_train.drop(columns=low_importance_features)
X_test_reduced = x_test.drop(columns=low_importance_features)
model_reduced = RandomForestRegressor()
model_reduced.fit(X_train_reduced, y_train)

# Compare R² before vs after
print(f"Original R²: {r2_score(y_test, model.predict(x_test)):.2f}")
print(f"Reduced R²: {r2_score(y_test, model_reduced.predict(X_test_reduced)):.2f}")

# Overfitting / Underfitting Analysis
y_train_pred = model.predict(x_train)
train_r2 = r2_score(y_train, y_train_pred)
test_r2 = r2_score(y_test, y_pred)
print("Training R²:", train_r2)
print("Testing R²:", test_r2)
print("R² Difference:", train_r2 - test_r2)


# Actual vs Predicted values
plt.figure(figsize=(6,6))
plt.scatter(y_test,y_pred,alpha=0.7)
plt.plot([y_test.min(),y_test.max()],[y_test.min(),y_test.max()],color='red',linestyle='--')
plt.xlabel("Actual Iron Time (Hours)")
plt.ylabel("Predicted Iron Time (Hours)")
plt.title("Actual vs Predicted Values")
plt.grid(True)
plt.show()

# Calculate residuals
residuals = y_test - y_pred

# Plot residuals
plt.figure(figsize=(6,6))
plt.scatter(y_test,residuals,alpha=0.7)
plt.axhline(y=0,color='red',linestyle='--')
plt.xlabel('Actual Iron Time')
plt.ylabel('Residuals')
plt.title('Residual Plot')
plt.grid(True)
plt.show()

# Define hyperparameters to test
param_grid = {
    "n_estimators": [100, 200],
    "max_depth": [None, 10, 20],
    "min_samples_split": [2, 5],
    "min_samples_leaf": [1, 2]
}

# Create GridSearchCV
grid_search = GridSearchCV(
    RandomForestRegressor(random_state=42),
    param_grid,
    cv=5,
    scoring="r2",
    n_jobs=-1
)

# Train using different combinations
grid_search.fit(x_train, y_train)
print("Best Parameters:")
print(grid_search.best_params_)
print("Best CV R²:")
print(grid_search.best_score_)

# Create the tuned Random Forest model
best_model = RandomForestRegressor(
    n_estimators=200,
    max_depth=20,
    min_samples_split=2,
    min_samples_leaf=1,
    random_state=42
)
# Train the tuned model
best_model.fit(x_train, y_train)

# Make predictions using the tuned model
y_pred_tuned = best_model.predict(x_test)

# Evaluate the tuned model
mae_tuned = mean_absolute_error(y_test, y_pred_tuned)
mse_tuned = mean_squared_error(y_test, y_pred_tuned)
rmse_tuned = np.sqrt(mse_tuned)
r2_tuned = r2_score(y_test, y_pred_tuned)
print("Tuned Model Performance")
print("MAE:", mae_tuned)
print("MSE:", mse_tuned)
print("RMSE:", rmse_tuned)
print("R²:", r2_tuned)

# Compare original and tuned models

print("Original Model:")
print("MAE:", mean_absolute_error(y_test, y_pred))
print("RMSE:", np.sqrt(mean_squared_error(y_test, y_pred)))
print("R²:", r2_score(y_test, y_pred))

print("\nTuned Model:")
print("MAE:", mae_tuned)
print("RMSE:", rmse_tuned)
print("R²:", r2_tuned)

# Training predictions for tuned model
y_train_pred_tuned = best_model.predict(x_train)

# Training R²
train_r2_tuned = r2_score(y_train, y_train_pred_tuned)

print("Tuned Model Training R²:", train_r2_tuned)
print("Tuned Model Testing R²:", r2_tuned)
print("R² Difference:", train_r2_tuned - r2_tuned)