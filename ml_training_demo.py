#!/usr/bin/env python3
"""
Neural Network Training Demo with Intentionally Bad Hyperparameters
This script will train for a long time with poor settings that the monitoring system should detect and fix.
"""

import torch
import torch.nn as nn
import torch.optim as optim
import torchvision
import torchvision.transforms as transforms
import time
import json
import logging
from datetime import datetime

# Configure logging to match what our monitoring system expects
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('training.log')
    ]
)

logger = logging.getLogger(__name__)

class SimpleNN(nn.Module):
    """Simple neural network for MNIST classification"""
    def __init__(self):
        super(SimpleNN, self).__init__()
        self.flatten = nn.Flatten()
        self.fc1 = nn.Linear(28 * 28, 512)
        self.fc2 = nn.Linear(512, 256)
        self.fc3 = nn.Linear(256, 10)
        self.dropout = nn.Dropout(0.2)
        self.relu = nn.ReLU()
    
    def forward(self, x):
        x = self.flatten(x)
        x = self.relu(self.fc1(x))
        x = self.dropout(x)
        x = self.relu(self.fc2(x))
        x = self.dropout(x)
        x = self.fc3(x)
        return x

class TrainingConfig:
    """Training configuration - intentionally bad settings"""
    def __init__(self):
        # INTENTIONALLY BAD HYPERPARAMETERS
        self.learning_rate = 10.0  # Way too high - will cause exploding gradients
        self.batch_size = 32
        self.num_epochs = 200  # Long training to give time for intervention
        self.weight_decay = 0.0
        self.momentum = 0.0  # No momentum 
        self.scheduler_step_size = 50
        self.scheduler_gamma = 1.0  # No learning rate decay
        
        # Thresholds for detecting issues
        self.loss_explosion_threshold = 50.0
        self.loss_stagnation_window = 10
        self.min_accuracy_improvement = 0.01
        
    def save(self, filepath='training_config.json'):
        """Save config to file so cursor-agent can modify it"""
        config_dict = {
            'learning_rate': self.learning_rate,
            'batch_size': self.batch_size,
            'num_epochs': self.num_epochs,
            'weight_decay': self.weight_decay,
            'momentum': self.momentum,
            'scheduler_step_size': self.scheduler_step_size,
            'scheduler_gamma': self.scheduler_gamma
        }
        
        with open(filepath, 'w') as f:
            json.dump(config_dict, f, indent=2)
        
        logger.info(f"Configuration saved to {filepath}")
    
    def load(self, filepath='training_config.json'):
        """Load config from file"""
        try:
            with open(filepath, 'r') as f:
                config_dict = json.load(f)
            
            self.learning_rate = config_dict.get('learning_rate', self.learning_rate)
            self.batch_size = config_dict.get('batch_size', self.batch_size) 
            self.num_epochs = config_dict.get('num_epochs', self.num_epochs)
            self.weight_decay = config_dict.get('weight_decay', self.weight_decay)
            self.momentum = config_dict.get('momentum', self.momentum)
            self.scheduler_step_size = config_dict.get('scheduler_step_size', self.scheduler_step_size)
            self.scheduler_gamma = config_dict.get('scheduler_gamma', self.scheduler_gamma)
            
            logger.info(f"Configuration loaded from {filepath}")
            return True
            
        except FileNotFoundError:
            logger.warning(f"Config file {filepath} not found, using defaults")
            return False
        except Exception as e:
            logger.error(f"Error loading config: {e}")
            return False

def get_data_loaders(batch_size=32):
    """Get MNIST data loaders"""
    transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize((0.1307,), (0.3081,))
    ])
    
    train_dataset = torchvision.datasets.MNIST(
        root='./data', train=True, download=True, transform=transform
    )
    test_dataset = torchvision.datasets.MNIST(
        root='./data', train=False, download=True, transform=transform
    )
    
    train_loader = torch.utils.data.DataLoader(
        train_dataset, batch_size=batch_size, shuffle=True
    )
    test_loader = torch.utils.data.DataLoader(
        test_dataset, batch_size=batch_size, shuffle=False
    )
    
    return train_loader, test_loader

def evaluate_model(model, test_loader, criterion, device):
    """Evaluate model on test set"""
    model.eval()
    test_loss = 0.0
    correct = 0
    total = 0
    
    with torch.no_grad():
        for data, target in test_loader:
            data, target = data.to(device), target.to(device)
            output = model(data)
            test_loss += criterion(output, target).item()
            
            pred = output.argmax(dim=1, keepdim=True)
            correct += pred.eq(target.view_as(pred)).sum().item()
            total += target.size(0)
    
    test_loss /= len(test_loader)
    accuracy = 100. * correct / total
    
    return test_loss, accuracy

def check_for_config_updates(config):
    """Check if config file has been updated and reload if necessary"""
    try:
        # Try to load updated config
        new_config = TrainingConfig()
        if new_config.load():
            # Check if learning rate changed significantly  
            if abs(new_config.learning_rate - config.learning_rate) > 0.001:
                logger.info(f"CONFIGURATION UPDATED: Learning rate changed from {config.learning_rate} to {new_config.learning_rate}")
                return new_config
            
            # Check other important parameters
            if (new_config.momentum != config.momentum or 
                new_config.weight_decay != config.weight_decay or
                new_config.scheduler_gamma != config.scheduler_gamma):
                logger.info("CONFIGURATION UPDATED: Training parameters modified")
                return new_config
                
    except Exception as e:
        logger.error(f"Error checking config updates: {e}")
    
    return None

def train_model():
    """Main training function with comprehensive logging"""
    logger.info("=" * 60)
    logger.info("STARTING NEURAL NETWORK TRAINING DEMO")
    logger.info("=" * 60)
    
    # Initialize configuration
    config = TrainingConfig()
    config.save()  # Save initial config for cursor-agent to modify
    
    logger.info(f"Initial Learning Rate: {config.learning_rate}")
    logger.info(f"Batch Size: {config.batch_size}")
    logger.info(f"Num Epochs: {config.num_epochs}")
    logger.info(f"Weight Decay: {config.weight_decay}")
    logger.info(f"Momentum: {config.momentum}")
    
    # Setup device
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Using device: {device}")
    
    # Load data
    logger.info("Loading MNIST dataset...")
    train_loader, test_loader = get_data_loaders(config.batch_size)
    logger.info(f"Training samples: {len(train_loader.dataset)}")
    logger.info(f"Test samples: {len(test_loader.dataset)}")
    
    # Initialize model
    model = SimpleNN().to(device)
    criterion = nn.CrossEntropyLoss()
    
    # Track training metrics
    loss_history = []
    accuracy_history = []
    best_accuracy = 0.0
    stagnation_counter = 0
    
    logger.info("Starting training loop...")
    training_start_time = time.time()
    
    for epoch in range(config.num_epochs):
        epoch_start_time = time.time()
        
        # Check for config updates every few epochs
        if epoch % 5 == 0:
            updated_config = check_for_config_updates(config)
            if updated_config:
                config = updated_config
                logger.info("RESTARTING OPTIMIZER with updated parameters")
                # Recreate optimizer with new parameters
                
        # Create/recreate optimizer based on current config
        optimizer = optim.SGD(
            model.parameters(), 
            lr=config.learning_rate,
            momentum=config.momentum,
            weight_decay=config.weight_decay
        )
        scheduler = optim.lr_scheduler.StepLR(
            optimizer,
            step_size=config.scheduler_step_size,
            gamma=config.scheduler_gamma
        )
        
        # Training phase
        model.train()
        running_loss = 0.0
        correct_train = 0
        total_train = 0
        
        for batch_idx, (data, target) in enumerate(train_loader):
            data, target = data.to(device), target.to(device)
            
            optimizer.zero_grad()
            output = model(data)
            loss = criterion(output, target)
            
            # Check for gradient explosion
            if torch.isnan(loss) or torch.isinf(loss):
                logger.error("CRITICAL ERROR: Loss is NaN or Inf - gradient explosion detected!")
                logger.error("TRAINING FAILED: Consider reducing learning rate")
                return
            
            if loss.item() > config.loss_explosion_threshold:
                logger.warning(f"WARNING: Loss explosion detected! Loss: {loss.item():.4f} > {config.loss_explosion_threshold}")
                logger.warning("SUGGESTION: Learning rate may be too high")
            
            loss.backward()
            
            # Check gradient norms
            total_norm = 0
            for p in model.parameters():
                if p.grad is not None:
                    param_norm = p.grad.data.norm(2)
                    total_norm += param_norm.item() ** 2
            total_norm = total_norm ** (1. / 2)
            
            if total_norm > 10.0:
                logger.warning(f"WARNING: Large gradient norm detected: {total_norm:.4f}")
                logger.warning("INDICATION: Possible gradient explosion, consider gradient clipping or lower learning rate")
            
            optimizer.step()
            
            running_loss += loss.item()
            
            # Track training accuracy
            pred = output.argmax(dim=1, keepdim=True)
            correct_train += pred.eq(target.view_as(pred)).sum().item()
            total_train += target.size(0)
            
            # Detailed logging every 100 batches
            if batch_idx % 100 == 0:
                current_lr = optimizer.param_groups[0]['lr']
                logger.info(f"Epoch {epoch+1}/{config.num_epochs}, Batch {batch_idx}/{len(train_loader)}: "
                          f"Loss: {loss.item():.4f}, LR: {current_lr:.6f}, Grad Norm: {total_norm:.4f}")
        
        # End of epoch evaluation
        scheduler.step()
        epoch_loss = running_loss / len(train_loader)
        train_accuracy = 100. * correct_train / total_train
        
        # Evaluate on test set
        test_loss, test_accuracy = evaluate_model(model, test_loader, criterion, device)
        
        # Track metrics
        loss_history.append(epoch_loss)
        accuracy_history.append(test_accuracy)
        
        epoch_time = time.time() - epoch_start_time
        current_lr = optimizer.param_groups[0]['lr']
        
        # Comprehensive epoch logging
        logger.info("=" * 80)
        logger.info(f"EPOCH {epoch+1}/{config.num_epochs} COMPLETE")
        logger.info(f"Train Loss: {epoch_loss:.4f} | Test Loss: {test_loss:.4f}")
        logger.info(f"Train Accuracy: {train_accuracy:.2f}% | Test Accuracy: {test_accuracy:.2f}%")
        logger.info(f"Learning Rate: {current_lr:.6f} | Epoch Time: {epoch_time:.2f}s")
        
        # Check for training issues
        if epoch_loss > 10.0:
            logger.error("ERROR: Training loss is very high - potential learning rate issue")
            logger.error("RECOMMENDATION: Reduce learning rate significantly")
        
        if len(loss_history) >= 5:
            recent_losses = loss_history[-5:]
            if all(l > recent_losses[0] for l in recent_losses[1:]):
                logger.warning("WARNING: Loss has been increasing for 5 consecutive epochs")
                logger.warning("POTENTIAL CAUSE: Learning rate too high or model overfitting")
        
        # Check for stagnation
        if test_accuracy > best_accuracy + config.min_accuracy_improvement:
            best_accuracy = test_accuracy
            stagnation_counter = 0
            logger.info(f"NEW BEST ACCURACY: {best_accuracy:.2f}%")
        else:
            stagnation_counter += 1
            if stagnation_counter >= config.loss_stagnation_window:
                logger.warning(f"WARNING: No improvement for {stagnation_counter} epochs")
                logger.warning("SUGGESTION: Consider learning rate decay, different optimizer, or architectural changes")
        
        # Check for divergence
        if epoch_loss > 100:
            logger.error("CRITICAL ERROR: Training diverged - loss exploded!")
            logger.error("EMERGENCY STOP: Training terminated to prevent further issues")
            break
        
        # Periodic detailed status
        if (epoch + 1) % 10 == 0:
            total_time = time.time() - training_start_time
            logger.info(f"TRAINING STATUS: {epoch+1}/{config.num_epochs} epochs, "
                       f"{total_time/60:.1f} minutes elapsed")
            logger.info(f"PERFORMANCE: Best accuracy {best_accuracy:.2f}%, "
                       f"Current loss {epoch_loss:.4f}")
        
        logger.info("=" * 80)
        
        # Sleep a bit to make training observable
        time.sleep(1)
    
    total_training_time = time.time() - training_start_time
    logger.info("=" * 60)
    logger.info("TRAINING COMPLETED")
    logger.info(f"Total Time: {total_training_time/60:.1f} minutes")
    logger.info(f"Best Accuracy: {best_accuracy:.2f}%")
    logger.info(f"Final Loss: {loss_history[-1] if loss_history else 'N/A'}")
    logger.info("=" * 60)

if __name__ == "__main__":
    try:
        train_model()
    except KeyboardInterrupt:
        logger.info("Training interrupted by user")
    except Exception as e:
        logger.error(f"Training failed with error: {e}")
        raise