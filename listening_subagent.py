"""
Listening Subagent - Monitors terminal streams and sends events to Orchestrator.
"""

import asyncio
import json
import re
import time
import logging
from typing import Dict, Any, Optional, List, Callable
import websockets
from websockets.server import WebSocketServerProtocol

from models import Event, EventKind

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TerminalMonitor:
    """Monitors terminal output and generates events"""
    
    def __init__(self, source_name: str = "terminal://local"):
        self.source_name = source_name
        self.event_patterns = self._build_patterns()
        self.last_events: Dict[str, float] = {}  # fingerprint -> timestamp
        self.debounce_window = 5.0  # seconds
    
    def _build_patterns(self) -> List[Dict[str, Any]]:
        """Build regex patterns for event detection"""
        return [
            {
                "pattern": re.compile(r"ERROR:?\s*(.+)", re.IGNORECASE),
                "kind": EventKind.PROCESS_LOG,
                "importance": 0.9,
                "extract": lambda m: {"line": m.group(0), "error_msg": m.group(1)}
            },
            {
                "pattern": re.compile(r"FATAL:?\s*(.+)", re.IGNORECASE), 
                "kind": EventKind.PROCESS_LOG,
                "importance": 1.0,
                "extract": lambda m: {"line": m.group(0), "error_msg": m.group(1)}
            },
            {
                "pattern": re.compile(r"WARN(?:ING)?:?\s*(.+)", re.IGNORECASE),
                "kind": EventKind.PROCESS_LOG,
                "importance": 0.6,
                "extract": lambda m: {"line": m.group(0), "warning_msg": m.group(1)}
            },
            {
                "pattern": re.compile(r"build\s+failed", re.IGNORECASE),
                "kind": EventKind.BUILD_FAILED,
                "importance": 0.95,
                "extract": lambda m: {"line": m.group(0), "proc": "build"}
            },
            {
                "pattern": re.compile(r"test.*failed|failed.*test", re.IGNORECASE),
                "kind": EventKind.TEST_FAILED,
                "importance": 0.85,
                "extract": lambda m: {"line": m.group(0), "proc": "test"}
            },
            {
                "pattern": re.compile(r"deploy.*failed|failed.*deploy", re.IGNORECASE),
                "kind": EventKind.DEPLOY_FAILED,
                "importance": 0.98,
                "extract": lambda m: {"line": m.group(0), "proc": "deploy"}
            },
            {
                "pattern": re.compile(r"Command '([^']+)' returned non-zero exit status (\d+)"),
                "kind": EventKind.PROCESS_EXIT,
                "importance": 0.8,
                "extract": lambda m: {
                    "line": m.group(0),
                    "command": m.group(1),
                    "exit_code": int(m.group(2)),
                    "proc": m.group(1).split()[0] if m.group(1) else "unknown"
                }
            },
            {
                "pattern": re.compile(r"Process exited with code (\d+)"),
                "kind": EventKind.PROCESS_EXIT,
                "importance": 0.7,
                "extract": lambda m: {
                    "line": m.group(0),
                    "exit_code": int(m.group(1)),
                    "proc": "unknown"
                }
            },
            {
                "pattern": re.compile(r"(?:npm|yarn|pip|cargo)\s+(?:ERR|ERROR)", re.IGNORECASE),
                "kind": EventKind.BUILD_FAILED,
                "importance": 0.9,
                "extract": lambda m: {"line": m.group(0), "proc": "package_manager"}
            },
            {
                "pattern": re.compile(r"(?:exception|traceback|stack\s+trace)", re.IGNORECASE),
                "kind": EventKind.ANOMALY,
                "importance": 0.85,
                "extract": lambda m: {"line": m.group(0), "anomaly_type": "exception"}
            }
        ]
    
    def parse_line(self, line: str, context: Optional[Dict[str, Any]] = None) -> Optional[Event]:
        """Parse a terminal line and generate an event if it matches patterns"""
        line = line.strip()
        if not line:
            return None
            
        for pattern_info in self.event_patterns:
            pattern = pattern_info["pattern"]
            match = pattern.search(line)
            
            if match:
                # Extract payload using the pattern's extract function
                payload = pattern_info["extract"](match)
                
                # Add context if provided
                if context:
                    payload.update(context)
                
                # Create event
                event = Event.create(
                    source=self.source_name,
                    kind=pattern_info["kind"],
                    payload=payload,
                    importance=pattern_info["importance"]
                )
                
                # Check debouncing
                if self._should_debounce(event):
                    logger.debug(f"Debouncing event: {event.fingerprint}")
                    return None
                
                # Update debounce tracker
                self.last_events[event.fingerprint] = event.ts
                
                logger.info(f"Generated event: {event.kind.value} - {payload.get('line', '')[:50]}...")
                return event
        
        # No patterns matched - create low-importance log event for INFO lines
        if any(level in line.upper() for level in ["INFO", "DEBUG", "TRACE"]):
            event = Event.create(
                source=self.source_name,
                kind=EventKind.PROCESS_LOG,
                payload={"line": line},
                importance=0.2
            )
            
            if not self._should_debounce(event):
                self.last_events[event.fingerprint] = event.ts
                return event
        
        return None
    
    def _should_debounce(self, event: Event) -> bool:
        """Check if this event should be debounced"""
        if event.fingerprint not in self.last_events:
            return False
            
        last_time = self.last_events[event.fingerprint]
        return (event.ts - last_time) < self.debounce_window


class ListeningSubagent:
    """WebSocket server that receives terminal streams and forwards events"""
    
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.monitor = TerminalMonitor()
        self.orchestrator_clients: List[WebSocketServerProtocol] = []
        self.event_queue = asyncio.Queue(maxsize=1000)
        self.stats = {
            "events_generated": 0,
            "events_sent": 0,
            "events_dropped": 0,
            "clients_connected": 0
        }
    
    
    async def process_terminal_input(self, terminal_data: str, context: Optional[Dict[str, Any]] = None):
        """Process terminal input and generate events"""
        lines = terminal_data.split('\n')
        
        for line in lines:
            event = self.monitor.parse_line(line, context)
            if event:
                self.stats["events_generated"] += 1
                
                # Add to queue with backpressure handling
                try:
                    await self.event_queue.put(event)
                except asyncio.QueueFull:
                    # Drop low-importance events when queue is full
                    if event.importance < 0.5:
                        self.stats["events_dropped"] += 1
                        logger.warning(f"Dropped low-importance event: {event.fingerprint}")
                    else:
                        # For high-importance events, try to make room
                        try:
                            old_event = self.event_queue.get_nowait()
                            self.stats["events_dropped"] += 1
                            await self.event_queue.put(event)
                            logger.warning(f"Dropped old event for high-importance: {old_event.fingerprint}")
                        except asyncio.QueueEmpty:
                            self.stats["events_dropped"] += 1
                            logger.error(f"Queue full, dropped high-importance event: {event.fingerprint}")
    
    async def event_forwarder(self):
        """Forward events from queue to orchestrator clients"""
        while True:
            try:
                event = await self.event_queue.get()
                
                if not self.orchestrator_clients:
                    # No clients connected, drop event
                    self.stats["events_dropped"] += 1
                    continue
                
                # Send to all connected orchestrators
                event_json = json.dumps(event.to_dict())
                disconnected_clients = []
                
                for client in self.orchestrator_clients:
                    try:
                        await client.send(event_json)
                        self.stats["events_sent"] += 1
                    except websockets.exceptions.ConnectionClosed:
                        disconnected_clients.append(client)
                    except Exception as e:
                        logger.error(f"Error sending event to client: {e}")
                        disconnected_clients.append(client)
                
                # Remove disconnected clients
                for client in disconnected_clients:
                    if client in self.orchestrator_clients:
                        self.orchestrator_clients.remove(client)
                        self.stats["clients_connected"] -= 1
                
            except Exception as e:
                logger.error(f"Error in event forwarder: {e}")
                await asyncio.sleep(1)
    
    async def serve_websocket(self):
        """Start the WebSocket server"""
        logger.info(f"Starting WebSocket server on {self.host}:{self.port}")
        
        async def websocket_handler(*args):
            """Handle websocket connections"""
            websocket = args[0]  # First argument is always websocket
            logger.info(f"Orchestrator connected from {websocket.remote_address}")
            self.orchestrator_clients.append(websocket)
            self.stats["clients_connected"] += 1
            
            try:
                await websocket.wait_closed()
            except websockets.exceptions.ConnectionClosed:
                pass
            finally:
                if websocket in self.orchestrator_clients:
                    self.orchestrator_clients.remove(websocket)
                    self.stats["clients_connected"] -= 1
                logger.info(f"Orchestrator disconnected from {websocket.remote_address}")
        
        async with websockets.serve(websocket_handler, self.host, self.port):
            await asyncio.Future()  # Run forever
    
    async def demo_terminal_simulator(self):
        """Demo: simulate terminal output for testing"""
        demo_lines = [
            "INFO: Starting build process...",
            "INFO: Installing dependencies...", 
            "INFO: Running tests...",
            "WARN: Deprecated API usage detected",
            "ERROR: Test failed: test_user_authentication",
            "ERROR: Build failed due to compilation errors",
            "Command 'npm test' returned non-zero exit status 1",
            "FATAL: Database connection failed",
            "INFO: Attempting retry...",
            "ERROR: Deploy failed - rolling back",
            "Process exited with code 2",
            "INFO: Build completed successfully"
        ]
        
        for line in demo_lines:
            logger.info(f"Simulating terminal line: {line}")
            await self.process_terminal_input(line, {"proc": "demo", "pid": 12345})
            await asyncio.sleep(2)  # Simulate real-time terminal output
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics"""
        return self.stats.copy()
    
    async def start(self, demo_mode: bool = False):
        """Start the listening subagent"""
        tasks = [
            asyncio.create_task(self.serve_websocket()),
            asyncio.create_task(self.event_forwarder())
        ]
        
        if demo_mode:
            tasks.append(asyncio.create_task(self.demo_terminal_simulator()))
        
        logger.info("Listening Subagent started")
        await asyncio.gather(*tasks)


async def main():
    """Main entry point"""
    import sys
    
    demo_mode = "--demo" in sys.argv
    subagent = ListeningSubagent()
    
    try:
        await subagent.start(demo_mode=demo_mode)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        print(f"\nFinal stats: {subagent.get_stats()}")


if __name__ == "__main__":
    asyncio.run(main())