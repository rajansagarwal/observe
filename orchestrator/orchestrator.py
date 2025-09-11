#!/usr/bin/env python3

import asyncio
import websockets
import json
import time
import os
import collections
import uuid
import subprocess
import openai
from typing import Dict, List, Deque

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
CURSOR_PROJECT = os.getenv("CURSOR_PROJECT", ".")
ORCH_DRY_RUN = os.getenv("ORCH_DRY_RUN", "false").lower() == "true"
RATE_LIMIT = int(os.getenv("RATE_LIMIT", "3"))  # actions per 10 minutes

if not OPENAI_API_KEY:
    print("Error: OPENAI_API_KEY environment variable required")
    exit(1)

openai.api_key = OPENAI_API_KEY

class Orchestrator:
    def __init__(self):
        self.context_windows: Dict[str, Deque] = collections.defaultdict(
            lambda: collections.deque(maxlen=200)
        )
        self.action_timestamps = []
        self.recent_actions = collections.defaultdict(list)  # correlation -> recent actions
        
        # Safe task allowlist
        self.safe_task_patterns = [
            "restart", "rollback", "toggle", "disable", "enable",
            "fix syntax", "add logging", "update config", "check status"
        ]

    def within_rate_limit(self) -> bool:
        """Check if we're within the rate limit"""
        now = time.time()
        # Remove actions older than 10 minutes
        self.action_timestamps = [ts for ts in self.action_timestamps if now - ts <= 600]
        return len(self.action_timestamps) < RATE_LIMIT

    def is_safe_task(self, task: str) -> bool:
        """Check if the task matches safe patterns"""
        task_lower = task.lower()
        return any(pattern in task_lower for pattern in self.safe_task_patterns)

    async def decide_and_maybe_act(self, correlation: str, cmd: str, new_lines: List[str]) -> Dict:
        """Main decision engine - analyze logs and potentially take action"""
        
        # Add new lines to context window
        self.context_windows[correlation].extend(new_lines)
        context = list(self.context_windows[correlation])[-120:]  # Keep context manageable
        
        # Build decision prompt
        context_text = "\n".join(context)
        system_prompt = """You are an orchestration brain that decides when to run safe, automated terminal remediation tasks.

You analyze command logs and decide whether to issue a Cursor CLI task to fix issues.

SAFETY GUIDELINES:
- Only suggest safe, reversible actions
- Prefer diagnostic/informational tasks over destructive ones
- Focus on common development issues (syntax errors, missing deps, config problems)
- Avoid file deletions, system changes, or risky operations

Return strict JSON format:
{
  "should_act": true|false,
  "task": "concise imperative task for cursor-agent (if should_act=true)",  
  "why": "brief explanation of decision",
  "risk": "low|medium|high"
}"""

        user_prompt = f"""Analyze this command execution and recent logs to decide if automated remediation is warranted.

Command: {cmd}

Recent logs (newest last):
{context_text}

Should we run an automated cursor-agent task to address any issues?"""

        try:
            response = openai.chat.completions.create(
                model="gpt-4",
                temperature=0,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=300
            )
            
            decision_text = response.choices[0].message.content.strip()
            decision = json.loads(decision_text)
            
        except Exception as e:
            print(f"LLM decision error: {e}")
            return {"decision": "llm_error", "error": str(e)}

        # Check if we should act
        if not decision.get("should_act", False):
            return {
                "decision": "no_action", 
                "why": decision.get("why", "LLM decided no action needed")
            }

        # Rate limiting check
        if not self.within_rate_limit():
            return {"decision": "rate_limited", "limit": RATE_LIMIT}

        # Safety check
        task = decision.get("task", "")
        if not self.is_safe_task(task):
            return {
                "decision": "unsafe_task", 
                "task": task,
                "why": "Task doesn't match safe patterns"
            }

        # Dry run mode
        if ORCH_DRY_RUN:
            return {
                "decision": "dry_run",
                "task": task,
                "why": decision.get("why", ""),
                "risk": decision.get("risk", "unknown")
            }

        # Execute the task
        return await self.execute_cursor_task(correlation, task, decision)

    async def execute_cursor_task(self, correlation: str, task: str, decision: Dict) -> Dict:
        """Execute a cursor-agent task"""
        
        # Record action timestamp
        self.action_timestamps.append(time.time())
        exec_id = uuid.uuid4().hex[:8]
        
        # Build cursor command
        cursor_cmd = [
            "cursor-agent", 
            "--project", CURSOR_PROJECT,
            "--task", f"{task}; Correlation={correlation}",
            "--non-interactive",
            "--timeout", "300"
        ]
        
        print(f"Executing: {' '.join(cursor_cmd)}")
        
        try:
            proc = subprocess.run(
                cursor_cmd,
                capture_output=True,
                text=True,
                timeout=330  # Slightly longer than cursor timeout
            )
            
            status = "succeeded" if proc.returncode == 0 else "failed"
            
            # Store recent action
            self.recent_actions[correlation].append({
                "exec_id": exec_id,
                "task": task,
                "status": status,
                "timestamp": time.time()
            })
            
            return {
                "decision": "acted",
                "exec_id": exec_id,
                "task": task,
                "status": status,
                "exit_code": proc.returncode,
                "stdout_tail": proc.stdout[-1500:] if proc.stdout else "",
                "stderr_tail": proc.stderr[-1500:] if proc.stderr else "",
                "why": decision.get("why", ""),
                "risk": decision.get("risk", "unknown")
            }
            
        except subprocess.TimeoutExpired:
            return {
                "decision": "acted",
                "exec_id": exec_id,
                "task": task,
                "status": "timeout",
                "why": decision.get("why", "")
            }
        except FileNotFoundError:
            return {
                "decision": "cursor_not_found",
                "task": task,
                "why": "cursor-agent command not found in PATH"
            }
        except Exception as e:
            return {
                "decision": "execution_error",
                "task": task,
                "error": str(e)
            }

    async def handle_event(self, websocket):
        """Handle incoming events from subagent"""
        try:
            async for message in websocket:
                try:
                    event = json.loads(message)
                    await self.process_event(event)
                except json.JSONDecodeError as e:
                    print(f"Invalid JSON from subagent: {e}")
                except Exception as e:
                    print(f"Error processing subagent event: {e}")
        except websockets.exceptions.ConnectionClosed:
            print("Subagent connection closed")

    async def process_event(self, event: Dict):
        """Process an event from the subagent"""
        
        lines = event.get("payload", {}).get("lines", [])
        cmd = event.get("payload", {}).get("cmd", "")
        correlation = event.get("correlation_key", "unknown")
        event_id = event.get("event_id", "")
        
        print(f"\n=== Event {event_id[:8]} (correlation: {correlation}) ===")
        
        if lines:
            print("Log lines:")
            for line in lines[-3:]:  # Show last 3 lines
                print(f"  {line}")
        
        # Make decision and potentially act
        result = await self.decide_and_maybe_act(correlation, cmd, lines)
        
        # Log result
        result_summary = {
            "event_id": event_id,
            "correlation": correlation,
            "result": result
        }
        
        print(f"Decision: {result['decision']}")
        if result.get("task"):
            print(f"Task: {result['task']}")
        if result.get("why"):
            print(f"Reason: {result['why']}")
        if result.get("status"):
            print(f"Status: {result['status']}")
            
        print(json.dumps(result_summary, indent=2))
        print("=" * 50)

async def main():
    print("Starting Cursor Observe Orchestrator")
    print(f"Cursor project: {CURSOR_PROJECT}")
    print(f"Rate limit: {RATE_LIMIT} actions per 10 minutes")
    print(f"Dry run mode: {ORCH_DRY_RUN}")
    print()
    
    orchestrator = Orchestrator()
    
    # Start WebSocket server to receive events from subagent
    async with websockets.serve(orchestrator.handle_event, "0.0.0.0", 8777):
        print("Listening for subagent connections on ws://0.0.0.0:8777/events")
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    asyncio.run(main())