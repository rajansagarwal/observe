"""
Core data models and contracts for the terminal monitoring system.
"""

import time
import uuid
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional, List
from enum import Enum


class EventKind(Enum):
    PROCESS_LOG = "process.log"
    PROCESS_EXIT = "process.exit"
    METRIC_THRESHOLD = "metric.threshold"
    ANOMALY = "anomaly"
    BUILD_FAILED = "build.failed"
    TEST_FAILED = "test.failed"
    DEPLOY_FAILED = "deploy.failed"


class ActionType(Enum):
    NOOP = "noop"
    NOTIFY = "notify"
    RUN_FIX = "run_fix"
    ROLLBACK = "rollback"
    OPEN_TICKET = "open_ticket"


class PolicyType(Enum):
    RULE = "rule"
    LLM = "llm"
    HYBRID = "hybrid"


class ExecutionStatus(Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    DUPLICATE = "duplicate"
    SKIPPED = "skipped"


@dataclass
class Event:
    """Event from Listening Subagent to Orchestrator"""
    event_id: str
    source: str
    ts: float
    kind: EventKind
    payload: Dict[str, Any]
    importance: float  # 0.0 to 1.0
    fingerprint: str
    correlation_key: str
    
    @classmethod
    def create(cls, source: str, kind: EventKind, payload: Dict[str, Any], 
               importance: float, correlation_key: Optional[str] = None) -> 'Event':
        event_id = str(uuid.uuid4())
        fingerprint = cls._generate_fingerprint(kind, payload)
        correlation_key = correlation_key or fingerprint
        
        return cls(
            event_id=event_id,
            source=source,
            ts=time.time(),
            kind=kind,
            payload=payload,
            importance=importance,
            fingerprint=fingerprint,
            correlation_key=correlation_key
        )
    
    @staticmethod
    def _generate_fingerprint(kind: EventKind, payload: Dict[str, Any]) -> str:
        """Generate a fingerprint for deduplication"""
        import hashlib
        
        # Extract key fields for fingerprinting
        key_data = f"{kind.value}"
        if "line" in payload:
            # For log lines, use first word and error type
            line = payload["line"]
            words = line.split()
            if words:
                key_data += f"#{words[0]}"
        if "proc" in payload:
            key_data += f"#{payload['proc']}"
        if "exit_code" in payload:
            key_data += f"#exit_{payload['exit_code']}"
            
        return hashlib.sha1(key_data.encode()).hexdigest()[:12]
    
    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result['kind'] = self.kind.value  # Convert enum to string
        return result


@dataclass
class Decision:
    """Orchestrator internal decision record"""
    decision_id: str
    event_id: str
    action: ActionType
    confidence: float  # 0.0 to 1.0
    policy: PolicyType
    reason: str
    dry_run: bool = False
    context: Optional[Dict[str, Any]] = None
    
    @classmethod
    def create(cls, event_id: str, action: ActionType, confidence: float,
               policy: PolicyType, reason: str, dry_run: bool = False,
               context: Optional[Dict[str, Any]] = None) -> 'Decision':
        return cls(
            decision_id=str(uuid.uuid4()),
            event_id=event_id,
            action=action,
            confidence=confidence,
            policy=policy,
            reason=reason,
            dry_run=dry_run,
            context=context or {}
        )
    
    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result['action'] = self.action.value  # Convert enum to string
        result['policy'] = self.policy.value  # Convert enum to string
        return result


@dataclass
class ExecutionRequest:
    """Orchestrator to Cursor CLI execution request"""
    exec_id: str
    tool: str
    command: str
    timeout_s: int
    on_conflict: str  # skip|retry|replace
    correlation_key: str
    project_path: str
    environment: str = "dev"
    
    @classmethod
    def create(cls, command: str, correlation_key: str, project_path: str,
               timeout_s: int = 300, tool: str = "cursor-agent",
               on_conflict: str = "skip", environment: str = "dev") -> 'ExecutionRequest':
        return cls(
            exec_id=str(uuid.uuid4()),
            tool=tool,
            command=command,
            timeout_s=timeout_s,
            on_conflict=on_conflict,
            correlation_key=correlation_key,
            project_path=project_path,
            environment=environment
        )
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionResult:
    """Cursor CLI to Orchestrator execution status"""
    exec_id: str
    status: ExecutionStatus
    exit_code: Optional[int] = None
    stdout_tail: Optional[str] = None
    stderr_tail: Optional[str] = None
    artifacts: Optional[List[Dict[str, str]]] = None
    ts: Optional[float] = None
    error_message: Optional[str] = None
    
    @classmethod
    def create(cls, exec_id: str, status: ExecutionStatus, 
               exit_code: Optional[int] = None, stdout: Optional[str] = None,
               stderr: Optional[str] = None, error_message: Optional[str] = None) -> 'ExecutionResult':
        return cls(
            exec_id=exec_id,
            status=status,
            exit_code=exit_code,
            stdout_tail=stdout[-2000:] if stdout else None,
            stderr_tail=stderr[-2000:] if stderr else None,
            artifacts=[],
            ts=time.time(),
            error_message=error_message
        )
    
    def to_dict(self) -> Dict[str, Any]:
        result = asdict(self)
        result['status'] = self.status.value  # Convert enum to string
        return result


@dataclass
class PolicyRule:
    """Rule-based policy configuration"""
    rule_id: str
    name: str
    conditions: Dict[str, Any]  # event matching conditions
    action: ActionType
    confidence: float
    enabled: bool = True
    environment_filter: Optional[List[str]] = None  # allowed environments
    
    def matches(self, event: Event, environment: str = "dev") -> bool:
        """Check if this rule matches the given event"""
        if not self.enabled:
            return False
            
        if self.environment_filter and environment not in self.environment_filter:
            return False
            
        # Check event kind
        if "kind" in self.conditions:
            expected_kinds = self.conditions["kind"]
            if isinstance(expected_kinds, str):
                expected_kinds = [expected_kinds]
            if event.kind.value not in expected_kinds:
                return False
        
        # Check payload conditions
        if "payload" in self.conditions:
            payload_conditions = self.conditions["payload"]
            for key, expected in payload_conditions.items():
                if key not in event.payload:
                    return False
                actual = event.payload[key]
                
                if isinstance(expected, dict):
                    if "contains" in expected:
                        if expected["contains"] not in str(actual):
                            return False
                    if "equals" in expected:
                        if actual != expected["equals"]:
                            return False
                    if "not_equals" in expected:
                        if actual == expected["not_equals"]:
                            return False
                else:
                    if actual != expected:
                        return False
        
        # Check importance threshold
        if "min_importance" in self.conditions:
            if event.importance < self.conditions["min_importance"]:
                return False
                
        return True
    
    @classmethod
    def create_builtin_rules(cls) -> List['PolicyRule']:
        """Create a set of built-in rules"""
        return [
            # Non-zero exit code triggers fix
            PolicyRule(
                rule_id="R001",
                name="Process Exit Failure",
                conditions={
                    "kind": ["process.exit"],
                    "payload": {"exit_code": {"not_equals": 0}},
                    "min_importance": 0.7
                },
                action=ActionType.RUN_FIX,
                confidence=0.9,
                environment_filter=["dev", "staging"]
            ),
            
            # Error keywords trigger notification
            PolicyRule(
                rule_id="R002", 
                name="Error Log Detection",
                conditions={
                    "kind": ["process.log"],
                    "payload": {"line": {"contains": "ERROR"}},
                    "min_importance": 0.5
                },
                action=ActionType.NOTIFY,
                confidence=0.8
            ),
            
            # Build failures trigger fix
            PolicyRule(
                rule_id="R003",
                name="Build Failure",
                conditions={
                    "kind": ["build.failed", "process.exit"],
                    "payload": {"proc": {"contains": "build"}},
                    "min_importance": 0.8
                },
                action=ActionType.RUN_FIX,
                confidence=0.95
            ),
            
            # Deploy failures trigger rollback in prod
            PolicyRule(
                rule_id="R004",
                name="Deploy Failure Rollback",
                conditions={
                    "kind": ["deploy.failed", "process.exit"],
                    "payload": {"proc": {"contains": "deploy"}},
                    "min_importance": 0.9
                },
                action=ActionType.ROLLBACK,
                confidence=0.98,
                environment_filter=["production", "prod"]
            ),
            
            # Test failures trigger fix in dev
            PolicyRule(
                rule_id="R005",
                name="Test Failure Fix",
                conditions={
                    "kind": ["test.failed", "process.exit"],
                    "payload": {"proc": {"contains": "test"}},
                    "min_importance": 0.6
                },
                action=ActionType.RUN_FIX,
                confidence=0.85,
                environment_filter=["dev", "staging"]
            )
        ]