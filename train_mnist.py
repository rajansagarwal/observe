#!/usr/bin/env python3
import torch
import torch.nn as nn
import torch.optim as optim
import torchvision
import torchvision.transforms as transforms
from torch.utils.data import DataLoader, random_split
import time
import numpy as np

class ConvNet(nn.Module):
    def __init__(self):
        super(ConvNet, self).__init__()
        self.conv1 = nn.Conv2d(1, 64, 3, padding=1)
        self.conv2 = nn.Conv2d(64, 128, 3, padding=1)
        self.conv3 = nn.Conv2d(128, 256, 3, padding=1)
        self.conv4 = nn.Conv2d(256, 512, 3, padding=1)
        self.pool = nn.MaxPool2d(2, 2)
        self.fc1 = nn.Linear(512 * 1 * 1, 2048)
        self.fc2 = nn.Linear(2048, 1024)
        self.fc3 = nn.Linear(1024, 10)
        self.dropout = nn.Dropout(0.1)
        
    def forward(self, x):
        x = self.pool(torch.relu(self.conv1(x)))
        x = self.pool(torch.relu(self.conv2(x)))
        x = self.pool(torch.relu(self.conv3(x)))
        x = self.pool(torch.relu(self.conv4(x)))
        x = x.view(-1, 512 * 1 * 1)
        x = self.dropout(torch.relu(self.fc1(x)))
        x = self.dropout(torch.relu(self.fc2(x)))
        x = self.fc3(x)
        return x

def train_model():
    print("Starting MNIST Training Pipeline")
    print(f"PyTorch version: {torch.__version__}")
    if torch.backends.mps.is_available():
        device = torch.device("mps")
        print("Using MPS (Apple Silicon)")
    elif torch.cuda.is_available():
        device = torch.device("cuda")
        print(f"Using GPU: {torch.cuda.get_device_name(0)}")
    else:
        device = torch.device("cpu")
        print("Using CPU")
    print("=" * 60)
    
    # Load and preprocess data
    print("Loading MNIST dataset...")
    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize((0.1307,), (0.3081,))
    ])
    
    # Load datasets
    full_train = torchvision.datasets.MNIST(
        root='./data', 
        train=True,
        download=True, 
        transform=transform
    )
    
    val_dataset = torchvision.datasets.MNIST(
        root='./data', 
        train=False,
        download=True, 
        transform=transform
    )
    
    # Use only 1000 training samples to demonstrate overfitting
    train_dataset, _ = random_split(full_train, [1000, len(full_train) - 1000])
    
    # Create data loaders
    train_loader = DataLoader(
        train_dataset,
        batch_size=64,
        shuffle=True,
        num_workers=2,
        drop_last=True
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=64,
        shuffle=False,
        num_workers=2,
        drop_last=True
    )
    
    print(f"Training samples: {len(train_dataset)}")
    print(f"Validation samples: {len(val_dataset)}")
    
    # Create model
    print("\nInitializing model...")
    model = ConvNet().to(device)
    total_params = sum(p.numel() for p in model.parameters())
    print(f"Total parameters: {total_params:,}")
    
    # Training setup
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    scheduler = optim.lr_scheduler.StepLR(optimizer, step_size=5, gamma=0.5)
    
    print("\nTraining Configuration:")
    print("Optimizer: Adam")
    print("Learning rate: 0.001 with StepLR scheduler")
    print("Batch size: 64")
    print("Epochs: 30")
    print("\n" + "=" * 60)
    
    # Training loop
    best_val_acc = 0.0
    train_losses = []
    val_losses = []
    train_accs = []
    val_accs = []
    
    print("\nTraining started...")
    for epoch in range(30):
        model.train()
        train_loss = 0.0
        train_correct = 0
        train_total = 0
        
        for i, (images, labels) in enumerate(train_loader):
            images, labels = images.to(device), labels.to(device)
            
            optimizer.zero_grad()
            outputs = model(images)
            
            # Debug: check shapes
            if i == 0:
                print(f"Debug - images shape: {images.shape}, labels shape: {labels.shape}, outputs shape: {outputs.shape}")
            
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            
            train_loss += loss.item()
            _, predicted = torch.max(outputs.data, 1)
            train_total += labels.size(0)
            train_correct += (predicted == labels).sum().item()
            
        train_loss = train_loss / len(train_loader)
        train_acc = 100 * train_correct / train_total
        train_losses.append(train_loss)
        train_accs.append(train_acc)
        
        # Validation
        model.eval()
        val_loss = 0.0
        val_correct = 0
        val_total = 0
        
        with torch.no_grad():
            for images, labels in val_loader:
                images, labels = images.to(device), labels.to(device)
                outputs = model(images)
                loss = criterion(outputs, labels)
                
                val_loss += loss.item()
                _, predicted = torch.max(outputs.data, 1)
                val_total += labels.size(0)
                val_correct += (predicted == labels).sum().item()
                
        val_loss = val_loss / len(val_loader)
        val_acc = 100 * val_correct / val_total
        val_losses.append(val_loss)
        val_accs.append(val_acc)
        
        # Update learning rate
        scheduler.step()
        current_lr = scheduler.get_last_lr()[0]
        
        # Print progress
        print(f"Epoch {epoch+1:2d}/30 - "
              f"train_loss: {train_loss:.4f} - "
              f"train_acc: {train_acc:.2f}% - "
              f"val_loss: {val_loss:.4f} - "
              f"val_acc: {val_acc:.2f}% - "
              f"lr: {current_lr:.6f}")
        
        # Save best model
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), 'best_model.pth')
            print(f"New best validation accuracy: {val_acc:.2f}%")
        
        # Early stopping check (but don't actually stop)
        if epoch > 10:
            if val_losses[-1] > val_losses[-2] and train_losses[-1] < train_losses[-2]:
                print("\nWarning: Validation loss increasing while training loss decreasing!")
                print("This may indicate overfitting, but continuing training...")
        
        time.sleep(0.1)  # Small delay to show progress
    
    print("\n" + "=" * 60)
    print("Training Summary:")
    
    # Calculate final metrics
    final_train_loss = train_losses[-1]
    final_val_loss = val_losses[-1]
    final_train_acc = train_accs[-1]
    final_val_acc = val_accs[-1]
    
    print(f"\nFinal Results:")
    print(f"Training Accuracy: {final_train_acc:.2f}% (Loss: {final_train_loss:.4f})")
    print(f"Validation Accuracy: {final_val_acc:.2f}% (Loss: {final_val_loss:.4f})")
    print(f"Accuracy Gap: {abs(final_train_acc - final_val_acc):.2f}%")
    
    # Show overfitting indicators
    print("\nModel Analysis:")
    
    if final_train_acc - final_val_acc > 5:
        print("Large gap between training and validation accuracy")
        print(f"   Gap: {final_train_acc - final_val_acc:.2f}%")
    
    if val_losses[-1] > val_losses[-5]:
        print("Validation loss increased in last 5 epochs")
        print(f"   Increase: {val_losses[-1] - val_losses[-5]:.4f}")
    
    if train_losses[-1] < train_losses[-5]:
        print("Training loss still decreasing in last 5 epochs")
        print(f"   Decrease: {train_losses[-5] - train_losses[-1]:.4f}")
    
    # Memory usage warning
    if torch.cuda.is_available():
        memory_used = torch.cuda.max_memory_allocated() / 1024**2
        print(f"\nPeak GPU Memory Usage: {memory_used:.1f} MB")
        if memory_used > 1000:
            print("High GPU memory usage detected")
    
    print("\nTraining completed!")

if __name__ == "__main__":
    try:
        train_model()
    except KeyboardInterrupt:
        print("\nTraining interrupted by user")
    except Exception as e:
        print(f"\nTraining failed: {str(e)}")
        raise