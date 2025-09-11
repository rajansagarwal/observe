"""
Configuration for Cursor Observe system.
"""

import os
from typing import Dict, Any, List


class Config:
    """Main configuration class"""
    
    # Listening Subagent Settings
    SUBAGENT_HOST = os.getenv("SUBAGENT_HOST", "localhost")
    SUBAGENT_PORT = int(os.getenv("SUBAGENT_PORT", "8765"))
    SUBAGENT_URI = f"ws://{SUBAGENT_HOST}:{SUBAGENT_PORT}"
    
    # Orchestrator Settings  
    ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
    PROJECT_PATH = os.getenv("PROJECT_PATH", "/srv/app")
    DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
    
    # Database
    DATABASE_PATH = os.getenv("DATABASE_PATH", "events.db")
    
    # Safety Guardrails
    MAX_ACTIONS_PER_HOUR = int(os.getenv("MAX_ACTIONS_PER_HOUR", "10"))
    MAX_ACTIONS_PER_DAY = int(os.getenv("MAX_ACTIONS_PER_DAY", "50"))
    
    # Environment-specific action allowlist
    ENVIRONMENT_ACTIONS = {
        "dev": ["run_fix", "notify", "open_ticket"],
        "staging": ["run_fix", "notify", "rollback"],
        "production": ["notify", "open_ticket"]  # Very limited in prod
    }
    
    # Event filtering
    MIN_IMPORTANCE_THRESHOLD = float(os.getenv("MIN_IMPORTANCE_THRESHOLD", "0.4"))
    DEBOUNCE_WINDOW_SECONDS = float(os.getenv("DEBOUNCE_WINDOW_SECONDS", "5.0"))
    
    # Cursor CLI settings
    CURSOR_CLI_TIMEOUT = int(os.getenv("CURSOR_CLI_TIMEOUT", "300"))
    CURSOR_CLI_PATH = os.getenv("CURSOR_CLI_PATH", "cursor-agent")
    
    # Notification settings (placeholder for future webhook/Slack integration)
    WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
    SLACK_TOKEN = os.getenv("SLACK_TOKEN", "")
    SLACK_CHANNEL = os.getenv("SLACK_CHANNEL", "#alerts")
    
    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def get_terminal_patterns(cls) -> List[Dict[str, Any]]:
        """Get terminal pattern configuration"""
        return [
            {
                "name": "Error Detection",
                "pattern": r"ERROR:?\s*(.+)",
                "kind": "process.log",
                "importance": 0.9,
                "flags": ["IGNORECASE"]
            },
            {
                "name": "Fatal Error",
                "pattern": r"FATAL:?\s*(.+)",
                "kind": "process.log", 
                "importance": 1.0,
                "flags": ["IGNORECASE"]
            },
            {
                "name": "Warning Detection",
                "pattern": r"WARN(?:ING)?:?\s*(.+)",
                "kind": "process.log",
                "importance": 0.6,
                "flags": ["IGNORECASE"]
            },
            {
                "name": "Build Failure",
                "pattern": r"build\s+failed",
                "kind": "build.failed",
                "importance": 0.95,
                "flags": ["IGNORECASE"]
            },
            {
                "name": "Test Failure",
                "pattern": r"test.*failed|failed.*test",
                "kind": "test.failed",
                "importance": 0.85,
                "flags": ["IGNORECASE"]
            },
            {
                "name": "Deploy Failure",
                "pattern": r"deploy.*failed|failed.*deploy",
                "kind": "deploy.failed",
                "importance": 0.98,
                "flags": ["IGNORECASE"]
            }
        ]
    
    @classmethod
    def validate(cls):
        """Validate configuration"""
        errors = []
        
        if cls.MAX_ACTIONS_PER_HOUR <= 0:
            errors.append("MAX_ACTIONS_PER_HOUR must be positive")
        
        if cls.MAX_ACTIONS_PER_DAY <= 0:
            errors.append("MAX_ACTIONS_PER_DAY must be positive")
            
        if cls.MIN_IMPORTANCE_THRESHOLD < 0 or cls.MIN_IMPORTANCE_THRESHOLD > 1:
            errors.append("MIN_IMPORTANCE_THRESHOLD must be between 0 and 1")
            
        if cls.ENVIRONMENT not in cls.ENVIRONMENT_ACTIONS:
            errors.append(f"Unknown environment: {cls.ENVIRONMENT}")
        
        if errors:
            raise ValueError("Configuration errors: " + "; ".join(errors))
        
        return True


# Environment-specific configurations
class DevConfig(Config):
    """Development environment configuration"""
    DRY_RUN = True
    MAX_ACTIONS_PER_HOUR = 20
    MIN_IMPORTANCE_THRESHOLD = 0.3


class StagingConfig(Config):
    """Staging environment configuration"""
    DRY_RUN = False
    MAX_ACTIONS_PER_HOUR = 15
    MIN_IMPORTANCE_THRESHOLD = 0.5


class ProductionConfig(Config):
    """Production environment configuration - very conservative"""
    DRY_RUN = True  # Always dry run in prod by default
    MAX_ACTIONS_PER_HOUR = 5
    MAX_ACTIONS_PER_DAY = 20
    MIN_IMPORTANCE_THRESHOLD = 0.8


def get_config(environment: str = None) -> Config:
    """Get configuration for environment"""
    env = environment or os.getenv("ENVIRONMENT", "dev")
    
    if env == "dev":
        return DevConfig()
    elif env == "staging":
        return StagingConfig()
    elif env in ["prod", "production"]:
        return ProductionConfig()
    else:
        return Config()