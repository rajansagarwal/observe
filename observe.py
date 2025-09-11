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
    """Handle bottom-anchored display like Claude Code"""
    
    def __init__(self):
        self.terminal_height = shutil.get_terminal_size().lines
        self.suggestion = None
        self.showing = False
        
    def show_suggestion(self, title: str, description: str, fix: str = None):
        """Show a fix suggestion at the bottom"""
        if self.showing:
            return  # Don't stack suggestions
            
        self.suggestion = {
            'title': title,
            'description': description,
            'fix': fix
        }
        self.showing = True
        self._render_bottom()
        
    def hide_suggestion(self):
        """Hide the current suggestion"""
        if not self.showing:
            return
        self.showing = False
        self._clear_bottom()
        
    def _render_bottom(self):
        """Render the bottom suggestion panel"""
        if not self.suggestion:
            return
            
        # Save cursor position and move to bottom
        print("\033[s", end="")  # Save cursor
        print(f"\033[{self.terminal_height-3};1H", end="")  # Move to bottom-3
        
        # Create the panel
        width = shutil.get_terminal_size().columns
        print("─" * width)
        print(f"FIX: {self.suggestion['title'][:width-6]}")
        print(f"     {self.suggestion['description'][:width-6]}")
        
        # Restore cursor
        print("\033[u", end="")  # Restore cursor
        
    def _clear_bottom(self):
        """Clear the bottom panel"""
        print("\033[s", end="")  # Save cursor
        print(f"\033[{self.terminal_height-3};1H", end="")  # Move to bottom-3
        
        # Clear 3 lines
        width = shutil.get_terminal_size().columns
        for _ in range(3):
            print(" " * width)
            
        print("\033[u", end="")  # Restore cursor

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
    """Run a command with clean bottom-anchored monitoring"""
    project_path = os.getcwd()
    
    # Reserve bottom 3 lines for suggestions
    print("\033[2J\033[1;1H", end="")  # Clear screen, move to top
    print("Observing:", " ".join(cmd))
    print("─" * shutil.get_terminal_size().columns)
    
    # Start the process
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT
    )
    
    output_buffer = []
    current_line = 3  # Start after header
    
    # Monitor output
    while True:
        line = await process.stdout.readline()
        if not line:
            break
            
        # Show output in main area (not bottom 3 lines)
        line = line.decode().rstrip()
        
        # Check if we're getting close to bottom
        if current_line >= display.terminal_height - 4:
            # Scroll by clearing and rewriting
            print("\033[2J\033[1;1H", end="")
            print("Observing:", " ".join(cmd))
            print("─" * shutil.get_terminal_size().columns)
            current_line = 3
            
        print(line, flush=True)
        current_line += 1
        
        # Add to buffer and analyze
        output_buffer.append(line)
        if len(output_buffer) >= 15:  # Analyze every 15 lines
            analysis = await analyze_output(
                "\n".join(output_buffer[-25:]),
                " ".join(cmd),
                project_path
            )
            if analysis and analysis.get("confidence", 0) >= 90:
                # Show clean suggestion at bottom
                display.show_suggestion(
                    f"{analysis['fix_type'].replace('_', ' ').title()} Issue Detected",
                    f"{analysis['issue']} • Press 'f' to fix or 'q' to dismiss"
                )
                
            output_buffer = output_buffer[-25:]  # Keep context
            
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
                f"Process Failed: {analysis['fix_type'].replace('_', ' ').title()}",
                f"{analysis['issue']} • Press 'f' to open Cursor or 'q' to exit"
            )
            
            # Wait for user input
            await wait_for_user_action(analysis)
            
    return exit_code

async def wait_for_user_action(analysis):
    """Wait for user to press 'f' to fix or 'q' to quit"""
    def get_key():
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(sys.stdin.fileno())
            key = sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        return key
    
    while True:
        try:
            key = get_key()
            if key.lower() == 'f':
                display.hide_suggestion()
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
                    
                    print("\nOpening Cursor to fix the issue...")
                except (subprocess.CalledProcessError, FileNotFoundError):
                    print("\nCursor not available")
                break
            elif key.lower() == 'q':
                display.hide_suggestion()
                break
        except KeyboardInterrupt:
            display.hide_suggestion()
            break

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