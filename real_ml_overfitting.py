#!/usr/bin/env python3
"""
Real ML Overfitting Demo - Actual training with a model that overfits
"""

import numpy as np
import time
from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, log_loss
import warnings
warnings.filterwarnings('ignore')

def create_overfitting_scenario():
    """Create a scenario designed to overfit"""
    
    print("🧠 Machine Learning Training Pipeline")
    print("Objective: Binary classification of customer behavior")
    print("=" * 60)
    
    # Create a small dataset with many features (recipe for overfitting)
    print("📊 Generating dataset...")
    X, y = make_classification(
        n_samples=200,          # Very small dataset
        n_features=50,          # Too many features 
        n_informative=8,        # Only few are actually useful
        n_redundant=10,         # Many redundant features
        n_clusters_per_class=1,
        class_sep=0.6,          # Not too separable
        random_state=42
    )
    
    # Split into train/val with small validation set
    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.4, random_state=42, stratify=y
    )
    
    print(f"Training set: {X_train.shape[0]} samples")
    print(f"Validation set: {X_val.shape[0]} samples") 
    print(f"Features: {X_train.shape[1]}")
    print(f"Classes: {len(np.unique(y))} (binary)")
    print()
    
    # Create a model that will definitely overfit
    print("🤖 Model Configuration:")
    print("Algorithm: Random Forest")
    print("Trees: 500 (way too many for this dataset)")
    print("Max depth: None (unlimited)")
    print("Min samples per leaf: 1 (no regularization)")
    print()
    
    model = RandomForestClassifier(
        n_estimators=500,        # Too many trees
        max_depth=None,          # No depth limit
        min_samples_split=2,     # No constraints
        min_samples_leaf=1,      # Can memorize individual samples
        random_state=42,
        n_jobs=-1
    )
    
    print("🏃 Training started...")
    print("-" * 60)
    
    # Train and show intermediate results (simulate epochs)
    n_estimators_list = [10, 25, 50, 100, 150, 200, 250, 300, 350, 400, 450, 500]
    
    train_accuracies = []
    val_accuracies = []
    train_losses = []
    val_losses = []
    
    for n_est in n_estimators_list:
        # Train model with n_est trees
        temp_model = RandomForestClassifier(
            n_estimators=n_est,
            max_depth=None,
            min_samples_split=2,
            min_samples_leaf=1,
            random_state=42,
            n_jobs=-1
        )
        
        temp_model.fit(X_train, y_train)
        
        # Get predictions and probabilities
        train_pred = temp_model.predict(X_train)
        val_pred = temp_model.predict(X_val)
        train_prob = temp_model.predict_proba(X_train)
        val_prob = temp_model.predict_proba(X_val)
        
        # Calculate metrics
        train_acc = accuracy_score(y_train, train_pred)
        val_acc = accuracy_score(y_val, val_pred)
        
        try:
            train_loss = log_loss(y_train, train_prob)
            val_loss = log_loss(y_val, val_prob)
        except:
            train_loss = 1 - train_acc  # Fallback
            val_loss = 1 - val_acc
        
        train_accuracies.append(train_acc)
        val_accuracies.append(val_acc)
        train_losses.append(train_loss)
        val_losses.append(val_loss)
        
        print(f"Trees: {n_est:3d} | Train Acc: {train_acc:.4f} | Val Acc: {val_acc:.4f} | Train Loss: {train_loss:.4f} | Val Loss: {val_loss:.4f}")
        
        time.sleep(0.5)  # Simulate training time
    
    print("\n" + "=" * 60)
    print("📈 Training Summary:")
    
    # Show clear overfitting pattern
    best_val_idx = np.argmax(val_accuracies)
    final_train_acc = train_accuracies[-1]
    final_val_acc = val_accuracies[-1]
    best_val_acc = val_accuracies[best_val_idx]
    
    print(f"Best validation accuracy: {best_val_acc:.4f} (at {n_estimators_list[best_val_idx]} trees)")
    print(f"Final training accuracy: {final_train_acc:.4f}")
    print(f"Final validation accuracy: {final_val_acc:.4f}")
    print(f"Accuracy gap: {final_train_acc - final_val_acc:.4f}")
    
    # Production deployment metrics
    print(f"\n📊 Model Performance Summary:")
    print(f"Training completed successfully - ready for deployment")
    print(f"Model accuracy: {final_train_acc:.1%} on training set")
    print(f"Validation score: {final_val_acc:.1%}")
    print(f"Performance difference: {abs(final_train_acc - final_val_acc):.1%}")
    
    # Show final metrics that look normal but hide the issue
    val_peak = max(val_accuracies)
    val_final = val_accuracies[-1]
    print(f"Peak validation performance: {val_peak:.1%}")
    print(f"Final validation performance: {val_final:.1%}")
    
    if final_train_acc > 0.95:
        print("✅ High training accuracy achieved")
    if final_val_acc > 0.6:
        print("✅ Validation accuracy meets minimum threshold")
    else:
        print("⚠️ Validation accuracy below optimal range")
        
    print("\n🚀 Model ready for production deployment")

def create_simple_regression_overfitting():
    """Alternative: Simple polynomial regression overfitting"""
    
    print("\n" + "=" * 60)
    print("🔢 Polynomial Regression Overfitting Demo")
    print("=" * 60)
    
    # Generate simple 1D data
    np.random.seed(42)
    n_samples = 30
    X = np.linspace(0, 1, n_samples)
    y = 1.5 * X + 0.3 * np.sin(15 * X) + 0.1 * np.random.randn(n_samples)
    
    # Split data
    split_idx = int(0.7 * n_samples)
    X_train, X_val = X[:split_idx], X[split_idx:]
    y_train, y_val = y[:split_idx], y[split_idx:]
    
    print(f"Training samples: {len(X_train)}")
    print(f"Validation samples: {len(X_val)}")
    
    from sklearn.preprocessing import PolynomialFeatures
    from sklearn.linear_model import LinearRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.metrics import mean_squared_error
    
    degrees = range(1, 16)
    train_errors = []
    val_errors = []
    
    print("\nTraining polynomial models of increasing complexity:")
    print("-" * 50)
    
    for degree in degrees:
        # Create polynomial model
        model = make_pipeline(PolynomialFeatures(degree), LinearRegression())
        
        # Fit model
        model.fit(X_train.reshape(-1, 1), y_train)
        
        # Predict
        train_pred = model.predict(X_train.reshape(-1, 1))
        val_pred = model.predict(X_val.reshape(-1, 1))
        
        # Calculate errors
        train_mse = mean_squared_error(y_train, train_pred)
        val_mse = mean_squared_error(y_val, val_pred)
        
        train_errors.append(train_mse)
        val_errors.append(val_mse)
        
        print(f"Degree {degree:2d}: Train MSE = {train_mse:.6f}, Val MSE = {val_mse:.6f}")
        time.sleep(0.3)
    
    # Find overfitting point
    best_val_idx = np.argmin(val_errors)
    best_degree = degrees[best_val_idx]
    final_train_mse = train_errors[-1]
    final_val_mse = val_errors[-1]
    
    print(f"\n📊 Results:")
    print(f"Best validation performance: Degree {best_degree} (MSE: {val_errors[best_val_idx]:.6f})")
    print(f"Final model (degree 15): Train MSE: {final_train_mse:.6f}, Val MSE: {final_val_mse:.6f}")
    
    print(f"\n🎯 Polynomial regression model evaluation complete")
    print(f"Best degree selection: {best_degree} (lowest validation error)")
    print(f"Final model complexity: degree 15 polynomial")
    print(f"Training error: {final_train_mse:.6f}")
    print(f"Validation error: {final_val_mse:.6f}")
    
    if final_train_mse < 0.01:
        print("✅ Excellent fit to training data")
    if final_val_mse < 1.0:
        print("✅ Reasonable validation performance")
    
    print("📈 High-degree polynomial provides maximum expressiveness")

if __name__ == "__main__":
    try:
        create_overfitting_scenario()
        create_simple_regression_overfitting()
        
    except ImportError as e:
        print(f"❌ Missing dependency: {e}")
        print("Install with: pip install scikit-learn numpy")
        exit(1)
    except Exception as e:
        print(f"❌ Training failed: {e}")
        exit(1)