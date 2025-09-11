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
import shutil
import termios
import tty

# Load API key from .env
load_dotenv()
if not os.getenv('OPENAI_API_KEY'):
    print("Error: OPENAI_API_KEY not set")
    sys.exit(1)

llm = OpenAI()

class BottomDisplay:
    """Simple bottom display for suggestions"""
    
    def __init__(self):
        self.showing = False
        
    def show_suggestion(self, title: str, description: str):
        """Show a fix suggestion"""
        if self.showing:
            return
            
        self.showing = True
        print("\n" + "═" * 80)
        print(f"FIX: {title}")
        print(f"     {description}")
        print("═" * 80)
        
    def hide_suggestion(self):
        """Hide suggestion"""
        self.showing = False

display = BottomDisplay()

async def analyze_output(output: str, cmd: str, project_path: str) -> Optional[Dict]:
    """Ask LLM to analyze output for HIGH CONFIDENCE issues only"""
    try:
        # More specific prompt for high confidence detection
        response = llm.chat.completions.create(
            model="gpt-4-turbo-preview", 
            messages=[{
                "role": "user",
                "content": f"""You are an expert code analyzer. Analyze this command output for CLEAR, ACTIONABLE issues.

Command: {cmd}
Output:
{output}

ONLY respond with an issue if you are 90%+ confident that:
1. There's a specific error/problem (not just warnings)
2. You know exactly what's wrong
3. You have a clear, simple fix

Respond with JSON:
{{"confidence": 0-100, "issue": "brief description", "fix_type": "import_error|dependency|syntax|config"}}

If confidence < 90 or unclear, respond: {{"confidence": 0}}
"""
            }],
            temperature=0.0
        )
        
        analysis = response.choices[0].message.content
        
        # Try to parse JSON response
        try:
            import json
            result = json.loads(analysis)
            if result.get("confidence", 0) < 90:
                return None
        except:
            return None
            
        # If we found a high-confidence issue, prepare the response
        cmd_parts = cmd.split()
        target_file = None
        for part in cmd_parts:
            if os.path.exists(os.path.join(project_path, part)):
                target_file = part
                break
        
        return {
            "issue": result.get("issue"),
            "fix_type": result.get("fix_type"),
            "file": target_file,
            "confidence": result.get("confidence")
        }
        
    except Exception as e:
        print(f"Analysis error: {e}")
        return None

async def run_with_monitoring(cmd: List[str]) -> int:
    """Run a command with monitoring and suggestions"""
    project_path = os.getcwd()
    
    print("Observing:", " ".join(cmd))
    print("─" * 80)
    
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
            
        line = line.decode().rstrip()
        print(line, flush=True)
        
        # Add to buffer and analyze
        output_buffer.append(line)
        if len(output_buffer) >= 10:  # Analyze every 10 lines
            analysis = await analyze_output(
                "\n".join(output_buffer[-20:]),
                " ".join(cmd),
                project_path
            )
            if analysis and analysis.get("confidence", 0) >= 90:
                display.show_suggestion(
                    f"{analysis['fix_type'].replace('_', ' ').title()} Issue",
                    f"{analysis['issue']} • Press 'f' to fix or any key to continue"
                )
                # Don't wait, just show and continue
                
            output_buffer = output_buffer[-20:]
            
    # Final analysis if process failed
    exit_code = await process.wait()
    if exit_code != 0:
        analysis = await analyze_output(
            "\n".join(output_buffer),
            " ".join(cmd),
            project_path
        )
        if analysis and analysis.get("confidence", 0) >= 90:
            display.show_suggestion(
                f"Process Failed - {analysis['fix_type'].replace('_', ' ').title()}",
                f"{analysis['issue']} • Press 'f' to open Cursor, any key to exit"
            )
            
            # Wait for user input on failure
            await wait_for_user_action(analysis)
            
    return exit_code

async def wait_for_user_action(analysis):
    """Wait for user to press 'f' to fix or any key to quit"""
    try:
        key = input("\nPress 'f' to fix or Enter to exit: ").strip().lower()
        
        if key == 'f':
            # Build cursor prompt
            cursor_prompt = f"""Fix this {analysis['fix_type']} issue:

File: {analysis.get('file', 'unknown')}  
Issue: {analysis['issue']}

Please read the file, identify the exact problem, and fix it with minimal changes."""
            
            try:
                # Use osascript to open Cursor in background
                subprocess.Popen([
                    "osascript", "-e", 
                    f'tell application "Cursor" to activate'
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                # Then send the prompt to cursor-agent in background
                subprocess.Popen([
                    "cursor-agent", "-p", cursor_prompt
                ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                print("Opening Cursor to fix the issue...")
            except (subprocess.CalledProcessError, FileNotFoundError):
                print("Cursor not available")
                
    except (KeyboardInterrupt, EOFError):
        print("\nExiting...")
    
    display.hide_suggestion()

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