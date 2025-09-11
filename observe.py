#!/usr/bin/env python3
"""
observe - Watch a command run and suggest fixes for issues
"""

import asyncio
import os
import sys
import subprocess
from typing import List, Optional, Dict
from openai import OpenAI
from dotenv import load_dotenv

# Load API key from .env
load_dotenv()
if not os.getenv('OPENAI_API_KEY'):
    print("Error: OPENAI_API_KEY not set")
    sys.exit(1)

llm = OpenAI()

async def analyze_output(output: str, cmd: str, project_path: str) -> Optional[Dict]:
    """Ask LLM to analyze output and build context for Cursor"""
    try:
        # First, get LLM's analysis of the issue
        response = llm.chat.completions.create(
            model="gpt-4-turbo-preview",
            messages=[{
                "role": "user",
                "content": f"""Analyze this command output for issues:

Command: {cmd}
Output:
{output}

If you spot a clear issue (error, performance problem, ML training issue, etc), explain:
1. What's the core problem?
2. What patterns in the output show this?
3. What type of fix is needed?

If there's no clear issue, respond with "No issues detected."
"""
            }],
            temperature=0.1
        )
        
        analysis = response.choices[0].message.content
        if analysis == "No issues detected.":
            return None
            
        # If we found an issue, get relevant files
        cmd_parts = cmd.split()
        target_file = None
        for part in cmd_parts:
            if os.path.exists(os.path.join(project_path, part)):
                target_file = part
                break
        
        if not target_file:
            return None
            
        # Build focused context for Cursor CLI
        cursor_prompt = f"""I'm monitoring this Python script and found an issue:

FILE: {target_file}
COMMAND: {cmd}

RECENT OUTPUT (showing the issue):
{output}

ANALYSIS:
{analysis}

Please:
1. Read and understand {target_file}
2. Verify the issue in the output
3. Consider the best fix approach
4. Make minimal but complete changes
5. Ensure the fix addresses the root cause

Then show me exactly what code changes to make (no explanations needed, just the code fix)."""

        return {
            "issue": analysis,
            "file": target_file,
            "prompt": cursor_prompt
        }
        
    except Exception as e:
        print(f"Analysis error: {e}")
        return None

async def run_with_monitoring(cmd: List[str]) -> int:
    """Run a command and monitor its output"""
    project_path = os.getcwd()
    
    print("OBSERVE MONITORING")
    print("=" * 60)
    
    # Start the process
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT
    )
    
    output_buffer = []
    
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
                "\n".join(output_buffer[-20:]),  # More context
                " ".join(cmd),
                project_path
            )
            if analysis:
                print("\nIssue detected:")
                print(analysis["issue"])
                print("\nOpening Cursor to fix...")
                
                # Call cursor-agent properly
                try:
                    subprocess.run(
                        ["cursor-agent", "-p", analysis["prompt"]],
                        check=True,
                        text=True
                    )
                except subprocess.CalledProcessError:
                    print("Error running cursor-agent")
                except FileNotFoundError:
                    print("cursor-agent not found - install Cursor CLI first")
                print()
                
            output_buffer = output_buffer[-20:]  # Keep more context
            
    # Final analysis if process failed
    exit_code = await process.wait()
    if exit_code != 0:
        analysis = await analyze_output(
            "\n".join(output_buffer),
            " ".join(cmd),
            project_path
        )
        if analysis:
            print("\nIssue detected:")
            print(analysis["issue"])
            print("\nOpening Cursor to fix...")
            try:
                subprocess.run(
                    ["cursor-agent", "-p", analysis["prompt"]],
                    check=True,
                    text=True
                )
            except subprocess.CalledProcessError:
                print("Error running cursor-agent")
            except FileNotFoundError:
                print("cursor-agent not found - install Cursor CLI first")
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