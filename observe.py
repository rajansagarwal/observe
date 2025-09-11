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
    """Fixed bottom panel like Claude Code"""
    
    def __init__(self):
        self.terminal_height = shutil.get_terminal_size().lines
        self.has_suggestion = False
        self.suggestion = None
        self.rendered_suggestion = False
        
    def show_suggestion(self, title: str, description: str):
        """Show fix in bottom panel"""
        if self.rendered_suggestion:
            return  # Don't duplicate
            
        self.has_suggestion = True
        self.suggestion = {"title": title, "description": description, "status": "ready"}
        self.rendered_suggestion = True
        self._render_bottom()
        
    def update_status(self, status: str):
        """Update the status of current suggestion"""
        if self.suggestion:
            self.suggestion["status"] = status
            self._render_bottom()
        
    def hide_suggestion(self):
        """Hide the suggestion"""
        if not self.has_suggestion:
            return
            
        self.has_suggestion = False
        self.rendered_suggestion = False
        self.suggestion = None
        self._clear_bottom()
        
    def _render_bottom(self):
        """Render suggestion at bottom"""
        # Save cursor position
        print("\033[s", end="")
        
        # Move to bottom-3 lines
        print(f"\033[{self.terminal_height-2};1H", end="")
        
        # Clear and render
        width = shutil.get_terminal_size().columns
        print("\033[2K", end="")  # Clear line
        print("─" * width)
        
        print("\033[2K", end="")  # Clear line
        
        status = self.suggestion.get('status', 'ready')
        if status == 'fixing':
            fix_text = f" FIXING: {self.suggestion['title']}..."
            controls = "Working..."
        elif status == 'done':
            fix_text = f" FIXED: {self.suggestion['title']}"
            controls = "Complete"
        elif status == 'failed':
            fix_text = f" FAILED: {self.suggestion['title']}"
            controls = "Error"
        else:  # ready
            fix_text = f" FIX: {self.suggestion['title']}"
            controls = "[Tab/Enter] Accept  [Esc] Dismiss"
            
        print(f"{fix_text:<{width-len(controls)-1}}{controls}")
        
        print("\033[2K", end="")  # Clear line
        desc = f" {self.suggestion['description']}"[:width-1]
        print(f"{desc:<{width}}")
        
        # Restore cursor
        print("\033[u", end="")
        
    def _clear_bottom(self):
        """Clear bottom panel"""
        print("\033[s", end="")  # Save cursor
        
        # Clear bottom 3 lines
        for i in range(3):
            print(f"\033[{self.terminal_height-2+i};1H", end="")
            print("\033[2K", end="")
            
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
    """Run command with fixed bottom panel interface"""
    project_path = os.getcwd()
    
    # Set up scrolling region to reserve bottom 3 lines
    terminal_height = shutil.get_terminal_size().lines
    print("\033[2J\033[H", end="")  # Clear screen
    print(f"\033[1;{terminal_height-3}r", end="")  # Set scroll region (top to height-3)
    
    print("Observing:", " ".join(cmd))
    print("─" * 80)
    
    # Start the process
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT
    )
    
    output_buffer = []
    current_analysis = None
    
    # Set up non-blocking input
    import select
    import threading
    import queue
    
    key_queue = queue.Queue()
    
    def input_handler():
        while True:
            if select.select([sys.stdin], [], [], 0.1)[0]:
                key = sys.stdin.read(1)
                key_queue.put(key)
    
    # Start input handler in background
    input_thread = threading.Thread(target=input_handler, daemon=True)
    input_thread.start()
    
    # Monitor output
    while True:
        line = await process.stdout.readline()
        if not line:
            break
            
        line = line.decode().rstrip()
        print(line, flush=True)
        
        # Check for keyboard input
        try:
            while not key_queue.empty():
                key = key_queue.get_nowait()
                if key in ['\t', '\r', '\n'] and current_analysis:  # Tab/Enter
                    await apply_fix(current_analysis)
                    display.hide_suggestion()
                    current_analysis = None
                elif key == '\x1b' and current_analysis:  # Escape
                    display.hide_suggestion()
                    current_analysis = None
        except queue.Empty:
            pass
        
        # Add to buffer and analyze
        output_buffer.append(line)
        if len(output_buffer) >= 10:
            analysis = await analyze_output(
                "\n".join(output_buffer[-20:]),
                " ".join(cmd),
                project_path
            )
            if analysis and analysis.get("confidence", 0) >= 90 and not current_analysis:
                current_analysis = analysis
                display.show_suggestion(
                    f"{analysis['fix_type'].replace('_', ' ').title()}",
                    analysis['issue']
                )
                
            output_buffer = output_buffer[-20:]
    
    # Reset scroll region
    print(f"\033[1;{terminal_height}r", end="")
    
    # Final analysis if process failed  
    exit_code = await process.wait()
    if exit_code != 0 and not current_analysis:
        analysis = await analyze_output(
            "\n".join(output_buffer),
            " ".join(cmd),
            project_path
        )
        if analysis and analysis.get("confidence", 0) >= 90:
            display.show_suggestion(
                f"Process Failed - {analysis['fix_type'].replace('_', ' ').title()}",
                analysis['issue']
            )
            await wait_for_fix_decision(analysis)
            
    return exit_code

async def apply_fix(analysis):
    """Apply the suggested fix with status updates"""
    # Show fixing status
    display.update_status('fixing')
    
    cursor_prompt = f"""Fix this {analysis['fix_type']} issue:

File: {analysis.get('file', 'unknown')}  
Issue: {analysis['issue']}

Please read the file, identify the exact problem, and fix it with minimal changes."""
    
    try:
        # First try to activate Cursor
        activate_result = subprocess.run([
            "osascript", "-e", 
            'tell application "Cursor" to activate'
        ], capture_output=True, text=True, check=False)
        
        if activate_result.returncode != 0:
            subprocess.run(["open", "-a", "Cursor"], check=False)
            import time
            time.sleep(2)
        
        # Try cursor-agent
        result = subprocess.run([
            "/Users/rajanagarwal/.local/bin/cursor-agent", "-p", cursor_prompt
        ], capture_output=True, text=True, timeout=10)
        
        if result.returncode == 0:
            display.update_status('done')
            # Auto-hide after 2 seconds
            import asyncio
            await asyncio.sleep(2)
            display.hide_suggestion()
        else:
            display.update_status('failed')
            # Fallback: just open the file
            if analysis.get('file'):
                subprocess.run(["cursor", analysis['file']], check=False)
        
    except subprocess.TimeoutExpired:
        display.update_status('failed')
    except Exception as e:
        display.update_status('failed')

async def wait_for_fix_decision(analysis):
    """Simple wait for final decision"""
    import select
    print("\nPress Tab/Enter to fix, Esc to exit: ", end="", flush=True)
    
    if select.select([sys.stdin], [], [], 30)[0]:  # 30 sec timeout
        key = sys.stdin.read(1)
        if key in ['\t', '\r', '\n']:
            await apply_fix(analysis)
    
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