from preprocess import x,y
from sklearn.ensemble import RandomForestRegressor
import pickle

#create a Random Forest Model
model=RandomForestRegressor(n_estimators=200,max_depth=20,min_samples_split=2,min_samples_leaf=1,random_state=42)

# Train the final model using the complete dataset
model.fit(x, y)

# Save the trained model
with open("../model/random_forest_model.pkl", "wb") as file:
    pickle.dump(model, file)
print("Final model trained successfully.")