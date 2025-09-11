#!/usr/bin/env python3

import asyncio
import websockets
import json
import hashlib
import os
import time
import openai
from typing import Dict, List, Tuple

ORCH_WS = os.getenv("ORCH_WS", "ws://127.0.0.1:8777/events")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not OPENAI_API_KEY:
    print("Error: OPENAI_API_KEY environment variable required")
    exit(1)

openai.api_key = OPENAI_API_KEY

def generate_fingerprint(lines: List[str]) -> str:
    """Generate a simple fingerprint for log lines"""
    text = "\n".join(lines)[:512]
    return hashlib.sha1(text.encode()).hexdigest()[:16]

async def gate_with_llm(lines: List[str], cmd: str) -> Tuple[bool, float, str]:
    """Use LLM to decide if logs should be forwarded to orchestrator"""
    try:
        prompt = f"""Classify if these logs warrant forwarding to a supervisor agent.
Return strict JSON: {{"forward": true|false, "importance": 0.0-1.0, "reason": "brief explanation"}}

Consider forwarding if logs show:
- Errors, exceptions, failures, crashes
- Timeouts or performance issues  
- Unexpected behavior or warnings
- Security concerns
- Process exits with non-zero codes

Command: {cmd}
Recent logs (showing last 15 lines):
{chr(10).join(lines[-15:])}"""

        response = openai.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=150
        )
        
        result_text = response.choices[0].message.content.strip()
        result = json.loads(result_text)
        
        return (
            bool(result.get("forward", False)),
            float(result.get("importance", 0.3)),
            str(result.get("reason", ""))
        )
    except Exception as e:
        print(f"LLM gate error: {e}")
        # Fallback: forward if contains obvious error indicators
        text = "\n".join(lines).lower()
        has_error = any(keyword in text for keyword in [
            "error", "exception", "traceback", "failed", "timeout",
            "crash", "panic", "fatal", "critical"
        ])
        return has_error, 0.8 if has_error else 0.2, f"fallback_heuristic"

class SubAgent:
    def __init__(self):
        self.orchestrator_ws = None
        
    async def connect_to_orchestrator(self):
        """Connect to orchestrator WebSocket"""
        try:
            self.orchestrator_ws = await websockets.connect(ORCH_WS)
            print(f"Connected to orchestrator at {ORCH_WS}")
        except Exception as e:
            print(f"Failed to connect to orchestrator: {e}")
            self.orchestrator_ws = None

    async def handle_ingest(self, websocket, path):
        """Handle incoming events from observe tool"""
        print(f"New observe connection from {websocket.remote_address}")
        
        try:
            async for message in websocket:
                try:
                    event = json.loads(message)
                    await self.process_event(event)
                except json.JSONDecodeError as e:
                    print(f"Invalid JSON received: {e}")
                except Exception as e:
                    print(f"Error processing event: {e}")
        except websockets.exceptions.ConnectionClosed:
            print("Observe connection closed")

    async def process_event(self, event: Dict):
        """Process an event and decide whether to forward to orchestrator"""
        lines = event.get("payload", {}).get("lines", [])
        cmd = event.get("payload", {}).get("cmd", "")
        
        # Add fingerprint
        if lines:
            event["fingerprint"] = generate_fingerprint(lines)
        
        # Quick heuristic check
        text = "\n".join(lines).lower()
        has_obvious_error = any(keyword in text for keyword in [
            "error", "exception", "traceback", "failed", "timeout",
            "crash", "panic", "fatal", "critical", "assertion"
        ])
        
        # Gate with LLM
        should_forward, importance, reason = await gate_with_llm(lines, cmd)
        
        # Update importance score
        event["importance"] = max(
            event.get("importance", 0.5),
            importance,
            0.9 if has_obvious_error else 0.0
        )
        
        # Forward if LLM says yes OR obvious error detected
        if should_forward or has_obvious_error or event.get("kind") == "process.exit":
            event["gate_reason"] = reason
            await self.forward_to_orchestrator(event)
            print(f"Forwarded event {event['event_id'][:8]} (importance: {event['importance']:.2f}, reason: {reason})")
        else:
            print(f"Dropped event {event['event_id'][:8]} (importance: {event['importance']:.2f}, reason: {reason})")

    async def forward_to_orchestrator(self, event: Dict):
        """Forward event to orchestrator"""
        if not self.orchestrator_ws:
            await self.connect_to_orchestrator()
        
        if self.orchestrator_ws:
            try:
                await self.orchestrator_ws.send(json.dumps(event))
            except websockets.exceptions.ConnectionClosed:
                print("Orchestrator connection lost, attempting reconnect...")
                await self.connect_to_orchestrator()
                if self.orchestrator_ws:
                    await self.orchestrator_ws.send(json.dumps(event))

async def main():
    print("Starting Cursor Observe Listening Subagent")
    print(f"Will forward important events to orchestrator at {ORCH_WS}")
    
    subagent = SubAgent()
    await subagent.connect_to_orchestrator()
    
    # Start WebSocket server to receive events from observe tool
    async with websockets.serve(subagent.handle_ingest, "0.0.0.0", 8765):
        print("Listening for observe connections on ws://0.0.0.0:8765/ingest")
        await asyncio.Future()  # Run forever

if __name__ == "__main__":
    asyncio.run(main())