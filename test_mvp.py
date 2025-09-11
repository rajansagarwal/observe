#!/usr/bin/env python3

import asyncio
import subprocess
import time
import os
import signal

def start_component(name, script_path):
    """Start a component and return the process"""
    print(f"Starting {name}...")
    proc = subprocess.Popen([
        "python3", script_path
    ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return proc

def test_observe_tool():
    """Test the observe tool with a simple command"""
    print("\n=== Testing observe tool ===")
    
    # Test successful command
    print("Testing successful command...")
    result = subprocess.run([
        "python3", "tools/observe.py", "echo", "Hello World"
    ], capture_output=True, text=True, timeout=10)
    
    print(f"Exit code: {result.returncode}")
    if result.stdout:
        print("STDOUT:", result.stdout)
    if result.stderr:
        print("STDERR:", result.stderr)
    
    # Test failing command
    print("\nTesting failing command...")
    result = subprocess.run([
        "python3", "tools/observe.py", "bash", "-c", "echo 'working'; echo 'ERROR: something failed' >&2; exit 1"
    ], capture_output=True, text=True, timeout=10)
    
    print(f"Exit code: {result.returncode}")
    if result.stdout:
        print("STDOUT:", result.stdout[-500:])  # Last 500 chars
    if result.stderr:
        print("STDERR:", result.stderr[-500:])

def main():
    print("=== Cursor Observe MVP Test ===")
    print()
    
    # Check environment
    if not os.getenv("OPENAI_API_KEY"):
        print("ERROR: OPENAI_API_KEY environment variable not set")
        print("Please set it in your environment or create a .env file")
        return 1
    
    print("Environment check passed")
    
    # Start orchestrator
    orchestrator_proc = start_component("Orchestrator", "orchestrator/orchestrator.py")
    time.sleep(2)
    
    # Start subagent  
    subagent_proc = start_component("Subagent", "listening-subagent/subagent.py")
    time.sleep(3)
    
    try:
        # Check if components are running
        if orchestrator_proc.poll() is not None:
            print("ERROR: Orchestrator failed to start")
            stdout, stderr = orchestrator_proc.communicate()
            print("STDOUT:", stdout[-500:] if stdout else "None")
            print("STDERR:", stderr[-500:] if stderr else "None")
            return 1
            
        if subagent_proc.poll() is not None:
            print("ERROR: Subagent failed to start")
            stdout, stderr = subagent_proc.communicate()
            print("STDOUT:", stdout[-500:] if stdout else "None") 
            print("STDERR:", stderr[-500:] if stderr else "None")
            return 1
            
        print("Both components started successfully")
        print("\nWait 5 seconds for WebSocket connections to establish...")
        time.sleep(5)
        
        # Test the observe tool
        test_observe_tool()
        
        print("\n=== Manual Test Instructions ===")
        print("The MVP components are running. To test manually:")
        print("1. In another terminal, run:")
        print("   python3 tools/observe.py bash -c 'echo working; echo ERROR failed; exit 1'")
        print("2. Check the orchestrator output for decisions")
        print("3. Try with your own commands")
        print("\nPress Ctrl+C to stop all components")
        
        # Keep running until interrupted
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            
    finally:
        # Clean up processes
        print("Stopping components...")
        for proc in [orchestrator_proc, subagent_proc]:
            if proc and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        
        print("All components stopped")

if __name__ == "__main__":
    exit(main())