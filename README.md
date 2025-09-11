# Cursor Observe

AI-powered command monitoring and debugging that integrates with the Cursor CLI.

## Installation

```bash
# Install with uv (recommended)
uv pip install -e .

# Or install with pip
pip install -e .
```

## Usage

Simply wrap any command with `observe`:

```bash
# Run a Python script with monitoring
observe python train_mnist.py

# Run a transformer training script
observe python train_transformer.py

# Works with any command
observe npm start
observe make test
```

## Examples

The repository includes two example ML training scripts that demonstrate overfitting:

1. `train_mnist.py` - CNN training on MNIST with clear overfitting patterns
2. `train_transformer.py` - BERT-based text classifier that overfits on a small dataset

Run them with observe to get AI-powered monitoring:

```bash
# Train MNIST CNN with monitoring
uv run observe python train_mnist.py

# Train transformer with monitoring
uv run observe python train_transformer.py
```

The observe wrapper will:
1. Monitor the command output in real-time
2. Detect potential issues (overfitting, errors, performance problems)
3. Suggest fixes using the Cursor CLI
4. Help debug and optimize your code

## Requirements

- Python 3.8+
- OpenAI API key (set as OPENAI_API_KEY environment variable)
- Cursor CLI installed
- GPU recommended for ML examples
