import joblib

# 1. Load the joblib file
# Replace 'your_model.joblib' with the actual name of your file
data = joblib.load('models/calorie_model.joblib')

# 2. Inspect the content
print(type(data))  # Tells you what kind of object it is (e.g., a dictionary, a RandomForestClassifier, etc.)
print(data)        # Displays the contents or model parameters
