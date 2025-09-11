#!/usr/bin/env python3
"""
Text Classification Example - Demonstrates overfitting with a Transformer
"""

import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader, random_split
from transformers import BertTokenizer, BertModel
import numpy as np
import time
from sklearn.metrics import classification_report
import pandas as pd
import warnings
warnings.filterwarnings('ignore')

class TextDataset(Dataset):
    """Simple text classification dataset"""
    def __init__(self, texts, labels, tokenizer, max_length=128):
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length
        
    def __len__(self):
        return len(self.texts)
        
    def __getitem__(self, idx):
        text = str(self.texts[idx])
        label = self.labels[idx]
        
        encoding = self.tokenizer.encode_plus(
            text,
            add_special_tokens=True,
            max_length=self.max_length,
            return_token_type_ids=False,
            padding='max_length',
            truncation=True,
            return_attention_mask=True,
            return_tensors='pt'
        )
        
        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'label': torch.tensor(label, dtype=torch.long)
        }

class TransformerClassifier(nn.Module):
    """Deliberately oversized transformer classifier"""
    def __init__(self, n_classes, model_name='bert-base-uncased'):
        super(TransformerClassifier, self).__init__()
        self.bert = BertModel.from_pretrained(model_name)
        
        # Oversized classifier head
        self.classifier = nn.Sequential(
            nn.Linear(768, 1024),
            nn.ReLU(),
            nn.Dropout(0.1),  # Very low dropout
            nn.Linear(1024, 512),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(512, n_classes)
        )
        
    def forward(self, input_ids, attention_mask):
        outputs = self.bert(
            input_ids=input_ids,
            attention_mask=attention_mask
        )
        pooled_output = outputs.pooler_output
        return self.classifier(pooled_output)

def create_dummy_data():
    """Create a small dataset that will encourage overfitting"""
    categories = ['tech', 'sports', 'politics', 'entertainment']
    
    # Very small dataset
    n_samples = 200
    texts = []
    labels = []
    
    for i in range(n_samples):
        category = categories[i % len(categories)]
        if category == 'tech':
            text = np.random.choice([
                "The new iPhone features advanced AI capabilities",
                "Google announces breakthrough in quantum computing",
                "Microsoft releases major Windows update",
                "Tesla's self-driving technology improves"
            ])
        elif category == 'sports':
            text = np.random.choice([
                "The team won their championship game last night",
                "Star player signs record-breaking contract",
                "Olympic athlete breaks world record",
                "Exciting match ends in overtime victory"
            ])
        elif category == 'politics':
            text = np.random.choice([
                "New legislation passed in senate today",
                "President announces policy changes",
                "Election results show close race",
                "International summit discusses climate change"
            ])
        else:  # entertainment
            text = np.random.choice([
                "Movie wins multiple academy awards",
                "Popular TV show announces final season",
                "Celebrity couple announces engagement",
                "New album tops music charts"
            ])
        
        texts.append(text)
        labels.append(categories.index(category))
    
    return texts, labels, categories

def train_model():
    """Train the model with clear overfitting signals"""
    
    print("🚀 Starting Text Classification Training")
    print(f"PyTorch version: {torch.__version__}")
    if torch.cuda.is_available():
        device = torch.device("cuda")
        print(f"Using GPU: {torch.cuda.get_device_name(0)}")
    else:
        device = torch.device("cpu")
        print("Using CPU")
    print("=" * 60)
    
    # Create dataset
    print("📊 Preparing dataset...")
    texts, labels, categories = create_dummy_data()
    
    # Initialize tokenizer
    tokenizer = BertTokenizer.from_pretrained('bert-base-uncased')
    
    # Create full dataset
    full_dataset = TextDataset(texts, labels, tokenizer)
    
    # Split into train/val
    train_size = int(0.8 * len(full_dataset))
    val_size = len(full_dataset) - train_size
    train_dataset, val_dataset = random_split(
        full_dataset, [train_size, val_size]
    )
    
    # Create data loaders
    train_loader = DataLoader(
        train_dataset,
        batch_size=16,
        shuffle=True
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=16,
        shuffle=False
    )
    
    print(f"Training samples: {len(train_dataset)}")
    print(f"Validation samples: {len(val_dataset)}")
    print(f"Classes: {categories}")
    
    # Initialize model
    print("\n🤖 Initializing model...")
    model = TransformerClassifier(len(categories))
    model = model.to(device)
    
    # Count parameters
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"Total parameters: {total_params:,}")
    print(f"Trainable parameters: {trainable_params:,}")
    
    # Training setup
    criterion = nn.CrossEntropyLoss()
    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)
    
    print("\n⚙️ Training Configuration:")
    print("Model: BERT + Oversized Classifier")
    print("Optimizer: AdamW")
    print("Learning rate: 2e-5")
    print("Batch size: 16")
    print("Epochs: 20")
    print("\n" + "=" * 60)
    
    # Training loop
    best_val_acc = 0.0
    train_losses = []
    val_losses = []
    train_accs = []
    val_accs = []
    
    print("\n🏃 Training started...")
    for epoch in range(20):
        # Training phase
        model.train()
        train_loss = 0.0
        train_correct = 0
        train_total = 0
        
        for batch in train_loader:
            input_ids = batch['input_ids'].to(device)
            attention_mask = batch['attention_mask'].to(device)
            labels = batch['label'].to(device)
            
            optimizer.zero_grad()
            outputs = model(input_ids, attention_mask)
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
        
        # Validation phase
        model.eval()
        val_loss = 0.0
        val_correct = 0
        val_total = 0
        val_preds = []
        val_true = []
        
        with torch.no_grad():
            for batch in val_loader:
                input_ids = batch['input_ids'].to(device)
                attention_mask = batch['attention_mask'].to(device)
                labels = batch['label'].to(device)
                
                outputs = model(input_ids, attention_mask)
                loss = criterion(outputs, labels)
                
                val_loss += loss.item()
                _, predicted = torch.max(outputs.data, 1)
                val_total += labels.size(0)
                val_correct += (predicted == labels).sum().item()
                
                val_preds.extend(predicted.cpu().numpy())
                val_true.extend(labels.cpu().numpy())
        
        val_loss = val_loss / len(val_loader)
        val_acc = 100 * val_correct / val_total
        val_losses.append(val_loss)
        val_accs.append(val_acc)
        
        # Print progress
        print(f"Epoch {epoch+1:2d}/20 - "
              f"train_loss: {train_loss:.4f} - "
              f"train_acc: {train_acc:.2f}% - "
              f"val_loss: {val_loss:.4f} - "
              f"val_acc: {val_acc:.2f}%")
        
        # Save best model
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), 'best_transformer.pth')
            print(f"✅ New best validation accuracy: {val_acc:.2f}%")
        
        # Early stopping check (but don't actually stop)
        if epoch > 5:
            if val_losses[-1] > val_losses[-2] and train_losses[-1] < train_losses[-2]:
                print("\n⚠️ Warning: Validation loss increasing while training loss decreasing!")
                print("This may indicate overfitting, but continuing training...")
        
        time.sleep(0.1)  # Small delay to show progress
    
    print("\n" + "=" * 60)
    print("📈 Training Summary:")
    
    # Calculate final metrics
    final_train_loss = train_losses[-1]
    final_val_loss = val_losses[-1]
    final_train_acc = train_accs[-1]
    final_val_acc = val_accs[-1]
    
    print(f"\nFinal Results:")
    print(f"Training Accuracy: {final_train_acc:.2f}% (Loss: {final_train_loss:.4f})")
    print(f"Validation Accuracy: {final_val_acc:.2f}% (Loss: {final_val_loss:.4f})")
    print(f"Accuracy Gap: {abs(final_train_acc - final_val_acc):.2f}%")
    
    # Show detailed metrics
    print("\n📊 Classification Report:")
    print(classification_report(val_true, val_preds, target_names=categories))
    
    # Show overfitting indicators
    print("\n🔍 Model Analysis:")
    
    if final_train_acc - final_val_acc > 10:
        print("⚠️ Large gap between training and validation accuracy")
        print(f"   Gap: {final_train_acc - final_val_acc:.2f}%")
    
    if val_losses[-1] > val_losses[-5]:
        print("⚠️ Validation loss increased in last 5 epochs")
        print(f"   Increase: {val_losses[-1] - val_losses[-5]:.4f}")
    
    if train_losses[-1] < train_losses[-5]:
        print("⚠️ Training loss still decreasing in last 5 epochs")
        print(f"   Decrease: {train_losses[-5] - train_losses[-1]:.4f}")
    
    # Memory usage warning
    if torch.cuda.is_available():
        memory_used = torch.cuda.max_memory_allocated() / 1024**2
        print(f"\n💾 Peak GPU Memory Usage: {memory_used:.1f} MB")
        if memory_used > 2000:
            print("⚠️ High GPU memory usage detected")
    
    print("\n🎯 Training completed!")

if __name__ == "__main__":
    try:
        train_model()
    except KeyboardInterrupt:
        print("\n⚠️ Training interrupted by user")
    except Exception as e:
        print(f"\n❌ Training failed: {str(e)}")
        raise
