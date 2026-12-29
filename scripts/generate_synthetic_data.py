import os
import pandas as pd
import numpy as np

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)

def generate_binary_classification(path):
    np.random.seed(42)
    n = 1000
    
    gender = np.random.choice(['Male', 'Female'], n)
    age = np.random.randint(18, 80, n)
    tenure = np.random.randint(1, 73, n)
    monthly_charges = np.random.uniform(20.0, 120.0, n)
    
    contract = np.random.choice(['Month-to-month', 'One year', 'Two year'], n, p=[0.5, 0.25, 0.25])
    internet_service = np.random.choice(['DSL', 'Fiber optic', 'No'], n, p=[0.3, 0.5, 0.2])
    payment_method = np.random.choice(['Electronic check', 'Mailed check', 'Bank transfer', 'Credit card'], n)
    
    # Generate realistic churn based on other features
    churn_prob = np.zeros(n)
    churn_prob += np.where(contract == 'Month-to-month', 0.2, -0.1)
    churn_prob += np.where(monthly_charges > 70, 0.1, -0.05)
    churn_prob += np.where(tenure < 12, 0.15, -0.1)
    churn_prob += np.where(internet_service == 'Fiber optic', 0.1, 0)
    
    # Normalize probabilities and add noise
    churn_prob = np.clip(churn_prob + 0.2 + np.random.normal(0, 0.1, n), 0, 1)
    churn = np.where(churn_prob > 0.5, 'Yes', 'No')
    
    # Calculate TotalCharges (with some noise)
    total_charges = monthly_charges * tenure * np.random.uniform(0.9, 1.1, n)
    
    df = pd.DataFrame({
        'CustomerID': [f'CUST_{i:04d}' for i in range(n)],
        'Gender': gender,
        'Age': age.astype(float), # to allow nans
        'Tenure': tenure,
        'MonthlyCharges': np.round(monthly_charges, 2),
        'TotalCharges': np.round(total_charges, 2),
        'Contract': contract,
        'InternetService': internet_service,
        'PaymentMethod': payment_method,
        'Churn': churn
    })
    
    # Inject missing values
    total_charges_missing_idx = np.random.choice(n, int(n * 0.05), replace=False)
    df.loc[total_charges_missing_idx, 'TotalCharges'] = np.nan
    
    age_missing_idx = np.random.choice(n, int(n * 0.05), replace=False)
    df.loc[age_missing_idx, 'Age'] = np.nan
    
    # Inject duplicates
    num_duplicates = int(n * 0.03)
    duplicate_rows = df.sample(n=num_duplicates, replace=True)
    df = pd.concat([df, duplicate_rows], ignore_index=True)
    
    df.to_csv(os.path.join(path, 'binary_classification.csv'), index=False)
    print("Generated binary_classification.csv")

def generate_regression(path):
    np.random.seed(42)
    n = 500
    
    bedrooms = np.random.randint(1, 6, n)
    bathrooms = np.random.uniform(1.0, 4.0, n).round(1)
    sqft = bedrooms * 500 + np.random.normal(500, 200, n)
    lot_size = sqft * 1.5 + np.random.normal(1000, 500, n)
    year_built = np.random.randint(1950, 2023, n)
    neighborhood = np.random.choice(['Downtown', 'Suburb', 'Rural', 'Uptown', 'Westside'], n)
    garage_spaces = np.random.randint(0, 4, n)
    has_pool = np.random.choice([0, 1], n, p=[0.8, 0.2])
    condition = np.random.choice(['Excellent', 'Good', 'Fair', 'Poor'], n, p=[0.2, 0.5, 0.2, 0.1])
    
    # Calculate Price based on features
    base_price = 50000
    price = base_price + (sqft * 150) + (bedrooms * 10000)
    
    neighborhood_mult = {'Downtown': 1.5, 'Uptown': 1.3, 'Suburb': 1.0, 'Westside': 1.1, 'Rural': 0.8}
    price *= np.array([neighborhood_mult[n] for n in neighborhood])
    
    condition_mult = {'Excellent': 1.2, 'Good': 1.0, 'Fair': 0.8, 'Poor': 0.6}
    price *= np.array([condition_mult[c] for c in condition])
    
    price += has_pool * 20000
    price += (year_built - 1950) * 500
    price += np.random.normal(0, 20000, n) # noise
    
    df = pd.DataFrame({
        'HouseID': [f'H_{i:04d}' for i in range(n)],
        'Bedrooms': bedrooms,
        'Bathrooms': bathrooms,
        'SquareFeet': np.round(sqft, 0),
        'LotSize': np.round(lot_size, 0),
        'YearBuilt': year_built,
        'Neighborhood': neighborhood,
        'GarageSpaces': garage_spaces,
        'HasPool': has_pool,
        'Condition': condition,
        'Price': np.round(price, 2)
    })
    
    # Missing values
    bathrooms_missing_idx = np.random.choice(n, int(n * 0.03), replace=False)
    df.loc[bathrooms_missing_idx, 'Bathrooms'] = np.nan
    
    lot_missing_idx = np.random.choice(n, int(n * 0.03), replace=False)
    df.loc[lot_missing_idx, 'LotSize'] = np.nan
    
    df.to_csv(os.path.join(path, 'regression.csv'), index=False)
    print("Generated regression.csv")

def generate_missing_heavy(path):
    np.random.seed(42)
    n = 200
    cols = 10
    
    data = np.random.randn(n, cols)
    df = pd.DataFrame(data, columns=[f'Feature_{i}' for i in range(cols)])
    
    # Add 30-50% missing values
    for col in df.columns:
        missing_pct = np.random.uniform(0.3, 0.5)
        missing_idx = np.random.choice(n, int(n * missing_pct), replace=False)
        df.loc[missing_idx, col] = np.nan
        
    df.to_csv(os.path.join(path, 'missing_heavy.csv'), index=False)
    print("Generated missing_heavy.csv")

def generate_mixed_types(path):
    np.random.seed(42)
    n = 300
    
    df = pd.DataFrame({
        'IntegerCol': np.random.randint(1, 100, n),
        'FloatCol': np.random.randn(n),
        'StringCat': np.random.choice(['A', 'B', 'C', 'D'], n),
        'BooleanCol': np.random.choice([0, 1], n),
        'DateString': pd.date_range('2020-01-01', periods=n).strftime('%Y-%m-%d'),
        'FreeText': ['This is text number ' + str(i) for i in range(n)],
        'EmailLike': [f'user{i}@example.com' for i in range(n)],
        'PhoneLike': [f'555-{np.random.randint(100,999)}-{np.random.randint(1000,9999)}' for i in range(n)]
    })
    
    df.to_csv(os.path.join(path, 'mixed_types.csv'), index=False)
    print("Generated mixed_types.csv")

def generate_duplicates_heavy(path):
    np.random.seed(42)
    n = 160 # original rows
    
    df = pd.DataFrame({
        'ColA': np.random.randint(1, 10, n),
        'ColB': np.random.randn(n),
        'ColC': np.random.choice(['X', 'Y', 'Z'], n),
        'ColD': np.random.choice([True, False], n),
        'ColE': np.random.uniform(0, 100, n)
    })
    
    # Add 20%+ exact duplicates
    duplicates = df.sample(n=40, replace=True)
    df = pd.concat([df, duplicates], ignore_index=True)
    
    # Shuffle
    df = df.sample(frac=1).reset_index(drop=True)
    
    df.to_csv(os.path.join(path, 'duplicates_heavy.csv'), index=False)
    print("Generated duplicates_heavy.csv")

def generate_high_cardinality(path):
    np.random.seed(42)
    n = 500
    
    df = pd.DataFrame({
        'HighCard': [f'Product_{np.random.randint(1, 150)}' for _ in range(n)],
        'LowCard': np.random.choice(['Type_A', 'Type_B', 'Type_C', 'Type_D', 'Type_E', 'Type_F', 'Type_G', 'Type_H', 'Type_I', 'Type_J'], n),
        'Num1': np.random.randn(n),
        'Num2': np.random.randint(1, 1000, n),
        'Num3': np.random.uniform(0, 1, n)
    })
    
    df.to_csv(os.path.join(path, 'high_cardinality.csv'), index=False)
    print("Generated high_cardinality.csv")

def generate_invalid(path):
    # Empty file
    open(os.path.join(path, 'invalid_empty.csv'), 'w').close()
    print("Generated invalid_empty.csv")
    
    # Malformed file
    with open(os.path.join(path, 'invalid_malformed.csv'), 'w', encoding='utf-8') as f:
        f.write("Col1,Col2,Col3\n")
        f.write("A,B,C\n")
        f.write("D,E\n") # Inconsistent columns
        f.write("F,G,H,I\n") # Inconsistent columns
        # write some invalid characters manually simulating a broken encoding
        # This part depends on how it's read, but simple inconsistent cols is malformed
    print("Generated invalid_malformed.csv")

if __name__ == "__main__":
    out_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'datasets', 'synthetic')
    ensure_dir(out_dir)
    
    generate_binary_classification(out_dir)
    generate_regression(out_dir)
    generate_missing_heavy(out_dir)
    generate_mixed_types(out_dir)
    generate_duplicates_heavy(out_dir)
    generate_high_cardinality(out_dir)
    generate_invalid(out_dir)
    
    print("All synthetic datasets generated successfully.")
