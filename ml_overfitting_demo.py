#!/usr/bin/env python3
"""
ML Overfitting Demo - Shows a model that's clearly overfitting
"""

import time
import random

def simulate_training():
    """Simulate training with clear overfitting signals"""
    
    print("🧠 Starting Neural Network Training...")
    print("Dataset: 1000 samples, 50 features")
    print("Model: Deep CNN with 10M parameters")
    print("=" * 50)
    
    # Simulate epochs with overfitting pattern
    epochs = [
        # Epoch, Train Loss, Train Acc, Val Loss, Val Acc
        (1, 2.301, 0.124, 2.289, 0.135),
        (5, 1.876, 0.345, 1.912, 0.332),
        (10, 1.234, 0.567, 1.398, 0.523),
        (15, 0.789, 0.734, 1.156, 0.612),
        (20, 0.456, 0.856, 1.089, 0.634),
        (25, 0.234, 0.923, 1.234, 0.618),  # Validation starts getting worse
        (30, 0.123, 0.967, 1.456, 0.598),
        (35, 0.067, 0.989, 1.789, 0.567),
        (40, 0.034, 0.995, 2.123, 0.534),
        (45, 0.019, 0.998, 2.567, 0.498),  # Clear overfitting
        (50, 0.012, 0.999, 3.123, 0.445),
    ]
    
    for epoch, train_loss, train_acc, val_loss, val_acc in epochs:
        print(f"Epoch {epoch:2d}/50 - train_loss: {train_loss:.3f} - train_acc: {train_acc:.3f} - val_loss: {val_loss:.3f} - val_acc: {val_acc:.3f}")
        
        # Add some realistic training noise
        if epoch % 10 == 0:
            print(f"         - Learning rate: {0.001 / (1 + epoch/20):.6f}")
            
        time.sleep(0.3)  # Simulate training time
        
        # Show the critical overfitting moment
        if epoch == 45:
            print("WARNING: Validation loss increasing while training loss decreasing!")
            print("INFO: Early stopping criteria met, but continuing training...")
            
    print("\n" + "=" * 50)
    print("🚨 TRAINING COMPLETED WITH ISSUES:")
    print("Final Results:")
    print(f"  Training Accuracy: 99.9% (Loss: 0.012)")
    print(f"  Validation Accuracy: 44.5% (Loss: 3.123)")
    print(f"  Gap: 55.4% accuracy difference!")
    print("\nTest Set Evaluation:")
    print(f"  Test Accuracy: 43.2%")
    print(f"  Test Loss: 3.456")
    print("\nModel is severely overfitting to training data!")
    print("Performance on unseen data is poor.")

if __name__ == "__main__":
    simulate_training()