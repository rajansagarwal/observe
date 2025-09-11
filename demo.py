#!/usr/bin/env python3
"""
Demo for cursor-observe
"""

import asyncio
import os
import sys
from observe import Observer
from models import LLM


def test_llm():
    """Test LLM functionality"""
    print("Testing LLM...")
    
    try:
        llm = LLM()
    except Exception as e:
        print(f"❌ {e}")
        return
    
    test_cases = [
        "INFO: Starting application",
        "ERROR: Module not found",
        "npm ERR! Test failed with exit code 1",
        "TypeError: Cannot read property 'user' of undefined"
    ]
    
    for test in test_cases:
        result = llm.analyze_output(test, "test command")
        status = "🔥" if result.should_fix else "ℹ️"
        print(f"{status} '{test}' -> {result.summary} (confidence: {result.confidence:.2f})")


async def run_demo():
    """Run demo with failing script"""
    print("Running demo...")
    
    # Create failing script
    script = "/tmp/demo_fail.py"
    with open(script, 'w') as f:
        f.write('''
print("Starting demo...")
import nonexistent_module  # This will fail
''')
    
    observer = Observer()
    try:
        await observer.run(["python3", script])
    finally:
        os.remove(script)


async def interactive():
    """Interactive testing"""
    print("Interactive demo - type commands to test")
    print("Examples: python3 -c 'import xyz', ls /bad/path")
    
    observer = Observer()
    
    while True:
        try:
            cmd = input("\nobserve> ").strip()
            if not cmd or cmd == 'quit':
                break
                
            await observer.run(cmd.split())
            
        except (KeyboardInterrupt, EOFError):
            break


def main():
    if len(sys.argv) == 1:
        print("Demo modes:")
        print("  python3 demo.py test        - Test LLM")
        print("  python3 demo.py demo        - Run demo")  
        print("  python3 demo.py interactive - Interactive")
        return
        
    mode = sys.argv[1]
    
    if mode == "test":
        test_llm()
    elif mode == "demo":
        asyncio.run(run_demo())
    elif mode == "interactive":
        asyncio.run(interactive())
    else:
        print(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()