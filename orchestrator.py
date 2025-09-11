"""
Orchestrator - Policy engine that makes decisions and executes Cursor CLI commands.
"""

import asyncio
import json
import logging
import sqlite3
import time
from typing import Dict, Any, Optional, List
import websockets

from models import (
    Event, Decision, ExecutionRequest, ExecutionResult,
    EventKind, ActionType, PolicyType, ExecutionStatus, PolicyRule
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PolicyEngine:
    """Rule-based policy engine for making decisions"""
    
    def __init__(self, environment: str = "dev"):
        self.environment = environment
        self.rules = PolicyRule.create_builtin_rules()
        logger.info(f"PolicyEngine initialized with {len(self.rules)} rules for environment: {environment}")
    
    def evaluate(self, event: Event) -> Decision:
        """Evaluate an event and make a decision"""
        
        # Find matching rules
        matching_rules = []
        for rule in self.rules:
            if rule.matches(event, self.environment):
                matching_rules.append(rule)
        
        if not matching_rules:
            # No rules matched - default to noop
            return Decision.create(
                event_id=event.event_id,
                action=ActionType.NOOP,
                confidence=0.5,
                policy=PolicyType.RULE,
                reason="No matching rules found"
            )
        
        # Use the highest confidence rule
        best_rule = max(matching_rules, key=lambda r: r.confidence)
        
        return Decision.create(
            event_id=event.event_id,
            action=best_rule.action,
            confidence=best_rule.confidence,
            policy=PolicyType.RULE,
            reason=f"Matched rule {best_rule.rule_id}: {best_rule.name}",
            context={"rule_id": best_rule.rule_id, "rule_name": best_rule.name}
        )
    
    def add_rule(self, rule: PolicyRule):
        """Add a custom rule"""
        self.rules.append(rule)
        logger.info(f"Added custom rule: {rule.rule_id} - {rule.name}")
    
    def disable_rule(self, rule_id: str):
        """Disable a rule by ID"""
        for rule in self.rules:
            if rule.rule_id == rule_id:
                rule.enabled = False
                logger.info(f"Disabled rule: {rule_id}")
                return
        logger.warning(f"Rule not found: {rule_id}")


class SafetyGuardrails:
    """Safety mechanisms and rate limiting"""
    
    def __init__(self, max_actions_per_hour: int = 10, max_actions_per_day: int = 50):
        self.max_actions_per_hour = max_actions_per_hour
        self.max_actions_per_day = max_actions_per_day
        self.action_history: List[float] = []
        self.blocked_environments = ["production", "prod"]  # Block prod by default
        self.allowed_actions_per_env = {
            "dev": [ActionType.RUN_FIX, ActionType.NOTIFY, ActionType.OPEN_TICKET],
            "staging": [ActionType.RUN_FIX, ActionType.NOTIFY, ActionType.ROLLBACK],
            "production": [ActionType.NOTIFY, ActionType.OPEN_TICKET]  # Very limited in prod
        }
    
    def check_rate_limit(self) -> bool:
        """Check if we're within rate limits"""
        now = time.time()
        
        # Clean old entries
        self.action_history = [t for t in self.action_history if now - t < 86400]  # 24 hours
        
        # Check hourly limit
        recent_actions = [t for t in self.action_history if now - t < 3600]  # 1 hour
        if len(recent_actions) >= self.max_actions_per_hour:
            logger.warning(f"Hourly rate limit exceeded: {len(recent_actions)}/{self.max_actions_per_hour}")
            return False
        
        # Check daily limit
        if len(self.action_history) >= self.max_actions_per_day:
            logger.warning(f"Daily rate limit exceeded: {len(self.action_history)}/{self.max_actions_per_day}")
            return False
        
        return True
    
    def is_action_allowed(self, action: ActionType, environment: str) -> bool:
        """Check if action is allowed in this environment"""
        if environment in self.blocked_environments and action in [ActionType.RUN_FIX, ActionType.ROLLBACK]:
            logger.warning(f"Action {action.value} blocked in environment: {environment}")
            return False
        
        allowed_actions = self.allowed_actions_per_env.get(environment, [])
        if action not in allowed_actions:
            logger.warning(f"Action {action.value} not allowed in environment: {environment}")
            return False
        
        return True
    
    def record_action(self):
        """Record that an action was taken"""
        self.action_history.append(time.time())
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current safety statistics"""
        now = time.time()
        recent_actions = [t for t in self.action_history if now - t < 3600]
        
        return {
            "actions_last_hour": len(recent_actions),
            "actions_last_day": len(self.action_history),
            "rate_limit_status": "OK" if self.check_rate_limit() else "LIMITED",
            "max_actions_per_hour": self.max_actions_per_hour,
            "max_actions_per_day": self.max_actions_per_day
        }


class CursorExecutor:
    """Executes Cursor CLI commands"""
    
    def __init__(self, default_project_path: str = "/srv/app", dry_run: bool = False):
        self.default_project_path = default_project_path
        self.dry_run = dry_run
        self.inflight: Dict[str, str] = {}  # correlation_key -> exec_id
    
    async def execute(self, decision: Decision, event: Event) -> ExecutionResult:
        """Execute a decision by running cursor CLI"""
        
        # Check for duplicate execution
        if event.correlation_key in self.inflight:
            return ExecutionResult.create(
                exec_id=self.inflight[event.correlation_key],
                status=ExecutionStatus.DUPLICATE
            )
        
        # Create execution request
        exec_request = self._build_execution_request(decision, event)
        
        if self.dry_run:
            logger.info(f"DRY RUN - Would execute: {exec_request.command}")
            return ExecutionResult.create(
                exec_id=exec_request.exec_id,
                status=ExecutionStatus.SUCCEEDED,
                stdout="DRY RUN - Command not executed"
            )
        
        # Track execution
        self.inflight[event.correlation_key] = exec_request.exec_id
        
        try:
            result = await self._run_cursor_command(exec_request)
            return result
        finally:
            # Clean up tracking
            self.inflight.pop(event.correlation_key, None)
    
    def _build_execution_request(self, decision: Decision, event: Event) -> ExecutionRequest:
        """Build cursor CLI command based on decision and event"""
        
        if decision.action == ActionType.RUN_FIX:
            if event.kind == EventKind.BUILD_FAILED:
                command = self._build_fix_command("Fix the build failure", event)
            elif event.kind == EventKind.TEST_FAILED:
                command = self._build_fix_command("Fix the failing tests", event)
            elif event.kind == EventKind.PROCESS_EXIT:
                proc = event.payload.get("proc", "unknown")
                command = self._build_fix_command(f"Fix the issue with {proc}", event)
            else:
                command = self._build_fix_command("Fix the reported error", event)
        
        elif decision.action == ActionType.ROLLBACK:
            command = self._build_rollback_command(event)
        
        else:
            # For notify/noop actions, just return a no-op command
            command = "echo 'No action required'"
        
        return ExecutionRequest.create(
            command=command,
            correlation_key=event.correlation_key,
            project_path=self.default_project_path,
            timeout_s=300
        )
    
    def _build_fix_command(self, task_description: str, event: Event) -> str:
        """Build a cursor command to fix an issue"""
        
        # Extract context from the event
        error_context = ""
        if "line" in event.payload:
            error_context = f"Error: {event.payload['line']}"
        if "proc" in event.payload:
            error_context += f" (Process: {event.payload['proc']})"
        if "exit_code" in event.payload:
            error_context += f" (Exit code: {event.payload['exit_code']})"
        
        # Build the full task prompt
        full_task = f"""
{task_description}

Context:
{error_context}

Requirements:
- Analyze the error and determine the root cause
- Make the minimal necessary changes to fix the issue
- Ensure the fix doesn't break other functionality
- Run appropriate tests to verify the fix
- If unable to fix automatically, provide a detailed explanation

Correlation: {event.correlation_key}
        """.strip()
        
        # Escape quotes for shell
        escaped_task = full_task.replace('"', '\\"').replace('\n', '\\n')
        
        return f'cursor-agent --project "{self.default_project_path}" --task "{escaped_task}" --non-interactive --timeout 300'
    
    def _build_rollback_command(self, event: Event) -> str:
        """Build a cursor command to rollback changes"""
        
        rollback_task = f"""
Rollback the last deployment or change that caused this failure.

Context:
Error: {event.payload.get('line', 'Deploy failed')}
Process: {event.payload.get('proc', 'deploy')}

Requirements:
- Identify the last successful commit/deployment
- Rollback to that state safely
- Verify health checks pass after rollback
- Document the rollback actions taken

Correlation: {event.correlation_key}
        """.strip()
        
        escaped_task = rollback_task.replace('"', '\\"').replace('\n', '\\n')
        
        return f'cursor-agent --project "{self.default_project_path}" --task "{escaped_task}" --non-interactive --timeout 600'
    
    async def _run_cursor_command(self, request: ExecutionRequest) -> ExecutionResult:
        """Actually run the cursor CLI command"""
        
        logger.info(f"Executing: {request.command[:100]}...")
        
        try:
            # Run the command with timeout
            proc = await asyncio.create_subprocess_shell(
                request.command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=request.project_path
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), 
                    timeout=request.timeout_s
                )
                
                status = ExecutionStatus.SUCCEEDED if proc.returncode == 0 else ExecutionStatus.FAILED
                
                return ExecutionResult.create(
                    exec_id=request.exec_id,
                    status=status,
                    exit_code=proc.returncode,
                    stdout=stdout.decode('utf-8') if stdout else None,
                    stderr=stderr.decode('utf-8') if stderr else None
                )
                
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                
                return ExecutionResult.create(
                    exec_id=request.exec_id,
                    status=ExecutionStatus.TIMEOUT,
                    error_message=f"Command timed out after {request.timeout_s} seconds"
                )
        
        except Exception as e:
            logger.error(f"Error executing command: {e}")
            return ExecutionResult.create(
                exec_id=request.exec_id,
                status=ExecutionStatus.FAILED,
                error_message=str(e)
            )


class EventStore:
    """SQLite-based event and decision storage"""
    
    def __init__(self, db_path: str = "events.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize the database schema"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    source TEXT,
                    timestamp REAL,
                    kind TEXT,
                    payload TEXT,
                    importance REAL,
                    fingerprint TEXT,
                    correlation_key TEXT
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS decisions (
                    decision_id TEXT PRIMARY KEY,
                    event_id TEXT,
                    action TEXT,
                    confidence REAL,
                    policy TEXT,
                    reason TEXT,
                    timestamp REAL,
                    FOREIGN KEY (event_id) REFERENCES events (event_id)
                )
            """)
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS executions (
                    exec_id TEXT PRIMARY KEY,
                    decision_id TEXT,
                    status TEXT,
                    exit_code INTEGER,
                    stdout_tail TEXT,
                    stderr_tail TEXT,
                    timestamp REAL,
                    FOREIGN KEY (decision_id) REFERENCES decisions (decision_id)
                )
            """)
            
            conn.commit()
        finally:
            conn.close()
    
    def store_event(self, event: Event):
        """Store an event"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("""
                INSERT OR REPLACE INTO events 
                (event_id, source, timestamp, kind, payload, importance, fingerprint, correlation_key)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                event.event_id, event.source, event.ts, event.kind.value,
                json.dumps(event.payload), event.importance, 
                event.fingerprint, event.correlation_key
            ))
            conn.commit()
        finally:
            conn.close()
    
    def store_decision(self, decision: Decision):
        """Store a decision"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("""
                INSERT OR REPLACE INTO decisions 
                (decision_id, event_id, action, confidence, policy, reason, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                decision.decision_id, decision.event_id, decision.action.value,
                decision.confidence, decision.policy.value, decision.reason, time.time()
            ))
            conn.commit()
        finally:
            conn.close()
    
    def store_execution(self, result: ExecutionResult, decision_id: str):
        """Store an execution result"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute("""
                INSERT OR REPLACE INTO executions 
                (exec_id, decision_id, status, exit_code, stdout_tail, stderr_tail, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                result.exec_id, decision_id, result.status.value, result.exit_code,
                result.stdout_tail, result.stderr_tail, result.ts
            ))
            conn.commit()
        finally:
            conn.close()


class Orchestrator:
    """Main orchestrator that coordinates everything"""
    
    def __init__(self, environment: str = "dev", project_path: str = "/srv/app", dry_run: bool = False):
        self.environment = environment
        self.event_queue = asyncio.Queue(maxsize=1000)
        self.policy_engine = PolicyEngine(environment)
        self.safety = SafetyGuardrails()
        self.executor = CursorExecutor(project_path, dry_run)
        self.event_store = EventStore()
        self.running = False
        
        # Statistics
        self.stats = {
            "events_processed": 0,
            "decisions_made": 0,
            "actions_executed": 0,
            "actions_blocked": 0
        }
    
    async def connect_to_subagent(self, uri: str = "ws://localhost:8765"):
        """Connect to the listening subagent"""
        logger.info(f"Connecting to listening subagent at {uri}")
        
        while self.running:
            try:
                async with websockets.connect(uri, ping_interval=30) as websocket:
                    logger.info("Connected to listening subagent")
                    
                    async for message in websocket:
                        try:
                            event_data = json.loads(message)
                            # Convert dict back to Event object
                            event = Event(
                                event_id=event_data["event_id"],
                                source=event_data["source"],
                                ts=event_data["ts"],
                                kind=EventKind(event_data["kind"]),
                                payload=event_data["payload"],
                                importance=event_data["importance"],
                                fingerprint=event_data["fingerprint"],
                                correlation_key=event_data["correlation_key"]
                            )
                            
                            await self.event_queue.put(event)
                            
                        except json.JSONDecodeError:
                            logger.error(f"Invalid JSON received: {message}")
                        except Exception as e:
                            logger.error(f"Error processing event: {e}")
                            
            except websockets.exceptions.ConnectionClosed:
                logger.warning("Connection to subagent lost, retrying in 5 seconds...")
                await asyncio.sleep(5)
            except Exception as e:
                logger.error(f"Error connecting to subagent: {e}")
                await asyncio.sleep(5)
    
    async def process_events(self):
        """Process events from the queue"""
        while self.running:
            try:
                event = await self.event_queue.get()
                self.stats["events_processed"] += 1
                
                # Store event
                self.event_store.store_event(event)
                
                # Make decision
                decision = self.policy_engine.evaluate(event)
                self.stats["decisions_made"] += 1
                
                # Store decision
                self.event_store.store_decision(decision)
                
                # Log the decision
                logger.info(f"Decision for event {event.event_id}: {decision.action.value} "
                           f"(confidence: {decision.confidence:.2f}) - {decision.reason}")
                
                # Execute if needed
                if decision.action != ActionType.NOOP:
                    await self._execute_decision(decision, event)
                
            except Exception as e:
                logger.error(f"Error processing event: {e}")
    
    async def _execute_decision(self, decision: Decision, event: Event):
        """Execute a decision with safety checks"""
        
        # Check safety guardrails
        if not self.safety.check_rate_limit():
            self.stats["actions_blocked"] += 1
            logger.warning(f"Action blocked by rate limit: {decision.action.value}")
            return
        
        if not self.safety.is_action_allowed(decision.action, self.environment):
            self.stats["actions_blocked"] += 1
            logger.warning(f"Action blocked by environment policy: {decision.action.value}")
            return
        
        # Execute the action
        try:
            if decision.action in [ActionType.RUN_FIX, ActionType.ROLLBACK]:
                result = await self.executor.execute(decision, event)
                
                # Store execution result
                self.event_store.store_execution(result, decision.decision_id)
                
                # Record action for rate limiting
                self.safety.record_action()
                self.stats["actions_executed"] += 1
                
                logger.info(f"Execution result: {result.status.value} (exec_id: {result.exec_id})")
                
                # TODO: Send notification to user channel (Slack, webhook, etc.)
                notification = {
                    "event": event.to_dict(),
                    "decision": decision.to_dict(),
                    "result": result.to_dict()
                }
                print(f"NOTIFICATION: {json.dumps(notification, indent=2)}")
            
            elif decision.action == ActionType.NOTIFY:
                logger.info(f"Notification: {event.payload.get('line', 'Unknown event')}")
                # TODO: Send to notification channel
                print(f"ALERT: {event.payload.get('line', 'Unknown event')}")
                self.stats["actions_executed"] += 1
                
        except Exception as e:
            logger.error(f"Error executing decision: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive statistics"""
        return {
            "orchestrator": self.stats.copy(),
            "safety": self.safety.get_stats(),
            "environment": self.environment,
            "queue_size": self.event_queue.qsize()
        }
    
    async def start(self, subagent_uri: str = "ws://localhost:8765"):
        """Start the orchestrator"""
        self.running = True
        logger.info(f"Starting Orchestrator in environment: {self.environment}")
        
        tasks = [
            asyncio.create_task(self.connect_to_subagent(subagent_uri)),
            asyncio.create_task(self.process_events())
        ]
        
        await asyncio.gather(*tasks)
    
    def stop(self):
        """Stop the orchestrator"""
        self.running = False
        logger.info("Stopping Orchestrator")


async def main():
    """Main entry point"""
    import sys
    
    # Parse command line arguments
    environment = "dev"
    project_path = "/srv/app" 
    dry_run = False
    
    if "--env" in sys.argv:
        idx = sys.argv.index("--env")
        if idx + 1 < len(sys.argv):
            environment = sys.argv[idx + 1]
    
    if "--project" in sys.argv:
        idx = sys.argv.index("--project")
        if idx + 1 < len(sys.argv):
            project_path = sys.argv[idx + 1]
    
    if "--dry-run" in sys.argv:
        dry_run = True
    
    orchestrator = Orchestrator(environment, project_path, dry_run)
    
    try:
        await orchestrator.start()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        orchestrator.stop()
        print(f"\nFinal stats: {orchestrator.get_stats()}")


if __name__ == "__main__":
    asyncio.run(main())