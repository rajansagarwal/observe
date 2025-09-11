#!/usr/bin/env python3
"""
Demo script to test the Cursor Observe system end-to-end.
"""

import asyncio
import json
import logging
import sys
import time
from listening_subagent import ListeningSubagent
from orchestrator import Orchestrator

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def run_demo():
    """Run a comprehensive demo of the system"""
    
    print("🚀 Starting Cursor Observe Demo")
    print("=" * 50)
    
    # Start listening subagent in demo mode
    subagent = ListeningSubagent(host="localhost", port=8765)
    
    # Start orchestrator in dev mode with dry run
    orchestrator = Orchestrator(environment="dev", project_path=".", dry_run=True)
    
    print("📡 Starting Listening Subagent...")
    subagent_task = asyncio.create_task(subagent.start(demo_mode=True))
    
    # Give subagent time to start
    await asyncio.sleep(2)
    
    print("🧠 Starting Orchestrator...")
    orchestrator_task = asyncio.create_task(orchestrator.start())
    
    # Give orchestrator time to connect
    await asyncio.sleep(2)
    
    print("✅ System is running! Monitoring terminal events...")
    print("📊 Watch the logs above to see events being processed")
    print("⏱️  Demo will run for 30 seconds, then show stats")
    print("-" * 50)
    
    # Let it run for a bit to see the demo events
    await asyncio.sleep(30)
    
    print("\n📈 Demo Statistics:")
    print("=" * 30)
    
    subagent_stats = subagent.get_stats()
    orchestrator_stats = orchestrator.get_stats()
    
    print(f"Events Generated: {subagent_stats['events_generated']}")
    print(f"Events Sent: {subagent_stats['events_sent']}")
    print(f"Events Processed: {orchestrator_stats['orchestrator']['events_processed']}")
    print(f"Decisions Made: {orchestrator_stats['orchestrator']['decisions_made']}")
    print(f"Actions Executed: {orchestrator_stats['orchestrator']['actions_executed']}")
    print(f"Actions Blocked: {orchestrator_stats['orchestrator']['actions_blocked']}")
    
    print("\n🛡️ Safety Status:")
    safety_stats = orchestrator_stats['safety']
    print(f"Rate Limit Status: {safety_stats['rate_limit_status']}")
    print(f"Actions Last Hour: {safety_stats['actions_last_hour']}")
    
    print("\n🎯 Demo completed successfully!")
    
    # Cancel tasks
    subagent_task.cancel()
    orchestrator_task.cancel()
    
    try:
        await subagent_task
    except asyncio.CancelledError:
        pass
    
    try:
        await orchestrator_task  
    except asyncio.CancelledError:
        pass


async def test_individual_components():
    """Test individual components"""
    
    print("🧪 Testing Individual Components")
    print("=" * 40)
    
    # Test event generation
    from listening_subagent import TerminalMonitor
    from models import EventKind
    
    monitor = TerminalMonitor()
    
    test_lines = [
        "INFO: Starting application...",
        "ERROR: Database connection failed", 
        "WARN: Deprecated API usage",
        "FATAL: Critical system failure",
        "Command 'npm test' returned non-zero exit status 1",
        "Build failed due to compilation errors"
    ]
    
    print("🔍 Testing Event Generation:")
    for line in test_lines:
        event = monitor.parse_line(line)
        if event:
            print(f"  ✅ {line[:30]}... -> {event.kind.value} (importance: {event.importance})")
        else:
            print(f"  ❌ {line[:30]}... -> No event generated")
    
    # Test policy engine
    from orchestrator import PolicyEngine
    from models import Event
    
    print("\n🧠 Testing Policy Engine:")
    policy = PolicyEngine("dev")
    
    # Create test events
    test_events = [
        Event.create("terminal://test", EventKind.PROCESS_EXIT, 
                    {"exit_code": 1, "proc": "build"}, 0.9),
        Event.create("terminal://test", EventKind.BUILD_FAILED, 
                    {"line": "Build failed", "proc": "build"}, 0.95),
        Event.create("terminal://test", EventKind.PROCESS_LOG, 
                    {"line": "INFO: Everything is fine"}, 0.2)
    ]
    
    for event in test_events:
        decision = policy.evaluate(event)
        print(f"  📋 {event.kind.value} -> {decision.action.value} "
              f"(confidence: {decision.confidence:.2f}) - {decision.reason}")
    
    print("\n✅ Component tests completed!")


async def interactive_demo():
    """Interactive demo where user can input terminal lines"""
    
    print("🎮 Interactive Demo Mode")
    print("=" * 30)
    print("Enter terminal lines to see how they're processed.")
    print("Type 'quit' to exit, 'stats' to see statistics.")
    print("-" * 30)
    
    from listening_subagent import TerminalMonitor
    from orchestrator import PolicyEngine
    
    monitor = TerminalMonitor()
    policy = PolicyEngine("dev")
    
    stats = {"events": 0, "decisions": 0}
    
    while True:
        try:
            line = input("terminal> ").strip()
            
            if line.lower() == 'quit':
                break
            elif line.lower() == 'stats':
                print(f"📊 Events: {stats['events']}, Decisions: {stats['decisions']}")
                continue
            elif not line:
                continue
            
            # Process the line
            event = monitor.parse_line(line)
            
            if event:
                stats["events"] += 1
                print(f"  🔥 Event: {event.kind.value} (importance: {event.importance:.2f})")
                
                # Make decision
                decision = policy.evaluate(event)
                stats["decisions"] += 1
                print(f"  💡 Decision: {decision.action.value} (confidence: {decision.confidence:.2f})")
                print(f"  📝 Reason: {decision.reason}")
                
                if decision.action.value != "noop":
                    print(f"  ⚡ Would execute: cursor-agent action for {event.correlation_key}")
            else:
                print("  ℹ️  No significant event detected")
            
            print()
                
        except KeyboardInterrupt:
            break
        except EOFError:
            break
    
    print(f"\n📊 Final stats: {stats['events']} events, {stats['decisions']} decisions")
    print("👋 Interactive demo ended.")


async def main():
    """Main entry point"""
    
    if len(sys.argv) > 1:
        mode = sys.argv[1]
        
        if mode == "test":
            await test_individual_components()
        elif mode == "interactive":
            await interactive_demo()
        elif mode == "full":
            await run_demo()
        else:
            print("Usage: python demo.py [test|interactive|full]")
            sys.exit(1)
    else:
        print("Cursor Observe Demo")
        print("==================")
        print("Available modes:")
        print("  python demo.py test        - Test individual components")
        print("  python demo.py interactive - Interactive terminal input")
        print("  python demo.py full        - Full end-to-end demo")
        print()
        print("Starting interactive demo...")
        await interactive_demo()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Demo interrupted by user")
    except Exception as e:
        logger.error(f"Demo failed: {e}")
        sys.exit(1)