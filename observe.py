#!/usr/bin/env python3
"""
observe - Watch a command run and suggest fixes for issues
"""

import asyncio
import os
import sys
from typing import List
from openai import OpenAI
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()
if not os.getenv('OPENAI_API_KEY'):
    print("Error: OPENAI_API_KEY not set")
    sys.exit(1)

llm = OpenAI()

async def analyze_output(output: str, cmd: str) -> str:
    """Ask LLM to analyze output for issues"""
    try:
        response = llm.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[{
                "role": "user",
                "content": f"""Analyze this command output for issues:

Command: {cmd}
Output:
{output}

If you spot a clear issue (error, performance problem, ML training issue, etc):
1. Explain the issue briefly
2. Show ONLY the exact code fix needed
3. No other commentary

If there's no clear issue, respond with "No issues detected."
"""
            }],
            temperature=0.1
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Analysis error: {e}"

async def run_with_monitoring(cmd: List[str]) -> int:
    """Run a command and monitor its output"""
    
    # Start the process
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT
    )
    
    output_buffer = []
    last_analysis = 0
    
    # Monitor output
    while True:
        line = await process.stdout.readline()
        if not line:
            break
            
        # Show output
        line = line.decode().rstrip()
        print(line, flush=True)
        
        # Add to buffer and maybe analyze
        output_buffer.append(line)
        if len(output_buffer) >= 10:  # Analyze every ~10 lines
            analysis = await analyze_output(
                "\n".join(output_buffer[-10:]), 
                " ".join(cmd)
            )
            if analysis != "No issues detected.":
                print("\n🔍 ISSUE DETECTED:")
                print(analysis)
                print()
            output_buffer = output_buffer[-10:]  # Keep recent context
            
    # Final analysis if process failed
    exit_code = await process.wait()
    if exit_code != 0:
        analysis = await analyze_output(
            "\n".join(output_buffer), 
            " ".join(cmd)
        )
        if analysis != "No issues detected.":
            print("\n🔍 ISSUE DETECTED:")
            print(analysis)
            print()
            
    return exit_code

def cli():
    """CLI entry point"""
    if len(sys.argv) < 2:
        print("Usage: observe <command>")
        print("Example: observe python script.py")
        sys.exit(1)
        
    try:
        exit_code = asyncio.run(run_with_monitoring(sys.argv[1:]))
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nInterrupted")
        sys.exit(130)

if __name__ == "__main__":
    cli()