# Cursor Observe - Terminal Monitoring System

A supplemental agent system that monitors terminal events in real-time and can autonomously trigger Cursor CLI actions based on configurable policies.

## Architecture

```
┌───────────────┐      events      ┌─────────────────┐      actions      ┌───────────────┐
│ Listening     │  ─────────────▶  │ Orchestrator    │  ───────────────▶ │ Cursor Agent  │
│ Subagent      │  (websocket)     │ (policy + state │  (cursor CLI)     │ (CLI/daemon)  │
│ (Terminal WS) │                  │  + router)      │                   └──────┬────────┘
└──────┬────────┘                  └────────┬────────┘                          │
       │   acks/flow control                │  status + logs                    │
       └────────────────────────────────────┴────────────────────────────────────┘
                                           │
                                           ▼
                                    ┌───────────────┐
                                    │ User channel  │
                                    │ (UI/Slack/API)│
                                    └───────────────┘
```

## Components

- **Listening Subagent**: Monitors terminal streams via websocket, filters and scores events
- **Orchestrator**: Policy engine that makes decisions and executes Cursor CLI commands
- **Safety Guardrails**: Rate limiting, environment isolation, and rollback capabilities

## Quick Start

### Basic Setup

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Try the demo**:
   ```bash
   python demo.py interactive
   ```

3. **Run full system**:
   ```bash
   # Terminal 1: Start listening subagent
   python listening_subagent.py --demo
   
   # Terminal 2: Start orchestrator
   python orchestrator.py --env dev --dry-run
   ```

### Production Setup

1. **Configure environment**:
   ```bash
   export ENVIRONMENT=staging
   export PROJECT_PATH=/path/to/your/project
   export MAX_ACTIONS_PER_HOUR=5
   ```

2. **Start services**:
   ```bash
   # Start listening subagent (connect to real terminal)
   python listening_subagent.py
   
   # Start orchestrator
   python orchestrator.py --env staging --project /path/to/project
   ```

## Demo Modes

- **Interactive**: `python demo.py interactive` - Type terminal lines to see processing
- **Component Test**: `python demo.py test` - Test individual components
- **Full Demo**: `python demo.py full` - Complete end-to-end demonstration

## Event Types Detected

The system automatically detects and responds to:

- **Process Failures**: Non-zero exit codes, command failures
- **Build Failures**: Compilation errors, package manager failures  
- **Test Failures**: Test suite failures, assertion errors
- **Deploy Failures**: Deployment process errors
- **Log Errors**: ERROR/FATAL/WARNING patterns in logs
- **Anomalies**: Exceptions, stack traces, unexpected patterns

## Policy Rules

Built-in rules include:

| Rule | Trigger | Action | Environment |
|------|---------|---------|-------------|
| R001 | Process exit ≠ 0 | Run Fix | dev, staging |
| R002 | ERROR in logs | Notify | all |
| R003 | Build failed | Run Fix | all |
| R004 | Deploy failed | Rollback | production |
| R005 | Test failed | Run Fix | dev, staging |

## Safety Features

- **Rate Limiting**: Max 10 actions/hour, 50/day (configurable)
- **Environment Isolation**: Production has limited auto-actions
- **Dry Run Mode**: Test policies without executing changes
- **Idempotency**: Prevents duplicate actions via correlation keys
- **Rollback Support**: Automatic rollback commands for deploy failures

## Configuration

Environment variables:

```bash
# Core settings
ENVIRONMENT=dev|staging|production
PROJECT_PATH=/path/to/project
DRY_RUN=true|false

# Safety limits  
MAX_ACTIONS_PER_HOUR=10
MAX_ACTIONS_PER_DAY=50
MIN_IMPORTANCE_THRESHOLD=0.4

# Network
SUBAGENT_HOST=localhost
SUBAGENT_PORT=8765

# Cursor CLI
CURSOR_CLI_TIMEOUT=300
CURSOR_CLI_PATH=cursor-agent
```

## Architecture Details

### Listening Subagent

- Connects to terminal/log streams via websocket
- Parses output using regex patterns
- Assigns importance scores (0.0-1.0)
- Implements debouncing and deduplication
- Handles backpressure by dropping low-importance events

### Orchestrator  

- Receives events from subagent
- Evaluates against policy rules
- Makes decisions with confidence scores
- Executes cursor-agent CLI commands
- Persists events/decisions to SQLite
- Implements safety guardrails

### Policy Engine

- Rule-based decision making
- Environment-aware policies
- Configurable confidence thresholds
- Support for custom rules
- Dry-run capabilities

## Cursor CLI Integration

The system generates cursor-agent commands like:

```bash
cursor-agent \
  --project /srv/app \
  --task "Fix the build failure. Error: npm ERR! Build failed" \
  --non-interactive \
  --timeout 300
```

Prompts include:
- Error context and process information
- Requirements for minimal fixes
- Test verification instructions  
- Rollback procedures for failures
- Correlation keys for tracking

## Extending the System

### Custom Rules

```python
from models import PolicyRule, ActionType, EventKind

custom_rule = PolicyRule(
    rule_id="R100",
    name="Custom Docker Failure",
    conditions={
        "kind": ["process.log"],
        "payload": {"line": {"contains": "docker"}},
        "min_importance": 0.8
    },
    action=ActionType.RUN_FIX,
    confidence=0.9
)

orchestrator.policy_engine.add_rule(custom_rule)
```

### Custom Event Patterns

```python
monitor.event_patterns.append({
    "pattern": re.compile(r"CUSTOM_ERROR: (.+)"),
    "kind": EventKind.ANOMALY,
    "importance": 0.95,
    "extract": lambda m: {"line": m.group(0), "error": m.group(1)}
})
```

## Monitoring

The system provides real-time statistics:

```python
# Get stats
stats = orchestrator.get_stats()
print(f"Events processed: {stats['orchestrator']['events_processed']}")
print(f"Actions executed: {stats['orchestrator']['actions_executed']}")
print(f"Rate limit status: {stats['safety']['rate_limit_status']}")
```

## Troubleshooting

### Common Issues

1. **No events detected**: Check terminal patterns and importance thresholds
2. **Actions not executing**: Verify environment permissions and rate limits  
3. **Connection issues**: Check websocket connectivity between components
4. **Cursor CLI failures**: Verify cursor-agent installation and project path

### Debug Mode

```bash
LOG_LEVEL=DEBUG python orchestrator.py --env dev --dry-run
```

### Database Inspection

```bash
sqlite3 events.db ".schema"
sqlite3 events.db "SELECT * FROM events ORDER BY timestamp DESC LIMIT 10;"
```