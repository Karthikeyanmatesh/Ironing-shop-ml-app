import pandas as pd 
from sklearn.preprocessing import OneHotEncoder
from statsmodels.tsa.stattools import adfuller
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
import matplotlib.pyplot as plt
from pathlib import Path
DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "daily_workload_dataset.csv"
df = pd.read_csv(DATA_PATH)
#convert the date object into data time
df['Date']=pd.to_datetime(df['Date'])
#Sort the date in ascending order 
df=df.sort_values('Date').reset_index(drop=True)

print(df["Date"].min())
print(df["Date"].max())
print(df["Date"].diff().value_counts())

# Set Date as the DataFrame index for SARIMAX
df=df.set_index('Date')

#Separate the target and exogenous variable
y=df['Workload_Tomorrow']
x=df[["Day_of_Week","Is_Festival_Period","Total_Orders_Today","Total_Clothes_Today","Pending_Orders_Carryover","Total_Revenue_Today"]]

#By using One Hot encoding to convert the categorical into numerical
encoded_data=OneHotEncoder(drop="first",sparse_output=False)
day_encoded=encoded_data.fit_transform(x[["Day_of_Week"]])
encoded_columns=encoded_data.get_feature_names_out(["Day_of_Week"])
day_encoded=pd.DataFrame(day_encoded,columns=encoded_columns,index=x.index)
x=x.drop(columns=["Day_of_Week"])
x=pd.concat([x,day_encoded],axis=1)

# Check the exogenous variables
print(x.dtypes)

#splitting perform according to the chronologically 
split_index=int(len(df)*0.8)
y_train=y.iloc[:split_index]
y_test=y.iloc[split_index:]
x_train=x.iloc[:split_index]
x_test=x.iloc[split_index:]
print(y_train.shape)
print(y_test.shape)
print(x_train.shape)
print(x_test.shape)

#Check stationarity of the training target
result=adfuller(y_train)
print("ADF: ",result[0])
print("p-value: ",result[1])

#first order differencing
y_train_diff=y_train.diff().dropna()
result1=adfuller(y_train_diff)
print("ADF Statistic after differencing: ",result1[0])
print("p-value after differencing: ",result1[1])

# Check the final exogenous variables
print(x_train.dtypes)
print(x_train.isnull().sum())
print(x_test.isnull().sum())


# ACF and PACF of the stationary series
fig, axes = plt.subplots(2, 1, figsize=(10, 8))

plot_acf(y_train_diff, ax=axes[0], lags=30)
plot_pacf(y_train_diff, ax=axes[1], lags=30)

plt.tight_layout()
plt.show()
