import pandas as pd
from sklearn.model_selection import train_test_split

#Load tha data
df=pd.read_csv("D:\Projects\Ironing shop app\Estimation of Ready time\data\ironing_shop_dataset_v3_augmented (1).csv")

#Here we need to convert the Service type and Day of Week ,categorical into a numerical by One-Hot Encoding
df=pd.get_dummies(df,columns=['Service_type','Day_of_Week'])

print(df.dtypes)

#Removing unnecessary columns 
df=df.drop(columns=['Order_ID','Customer_ID','Total_Cost'])

#Separate the feature and target variables
x=df.drop("Actual_Iron_Time_Hours",axis=1)
y=df["Actual_Iron_Time_Hours"]
print("X shape:", x.shape)
print("y shape:", y.shape)

#Splitting the dataset
x_train,x_test,y_train,y_test=train_test_split(x,y,test_size=0.2,random_state=42)

# Check the training and testing shapes
print("\nTraining shape:")
print(x_train.shape)

print("Testing shape:")
print(x_test.shape)