#!/usr/bin/env python3
"""
Observe - Simple command wrapper with LLM analysis and auto-fixes
"""

import asyncio
import os
import subprocess
import sys
import time
import shutil
from typing import List, Optional

from models import LLM, AnalysisResult


class UI:
    """Simple split terminal UI"""
    
    def __init__(self):
        self.width = shutil.get_terminal_size().columns
        self.height = shutil.get_terminal_size().lines
        self.output_lines = []
        self.suggestion = None
        self.output_area = self.height - 8  # Reserve 8 lines for suggestions
        
        # Colors
        self.RESET = "\033[0m"
        self.BOLD = "\033[1m" 
        self.GREEN = "\033[32m"
        self.RED = "\033[31m"
        self.YELLOW = "\033[33m"
        self.BLUE = "\033[34m"
        self.GRAY = "\033[90m"
        
    def init(self):
        """Initialize split view"""
        print("\033[2J\033[H", end="")  # Clear screen, move cursor home
        self._draw_header()
        self._draw_separator()
        self._draw_suggestion_area()
        
    def add_output(self, line: str):
        """Add output line"""
        self.output_lines.append(line)
        if len(self.output_lines) > self.output_area - 3:
            self.output_lines = self.output_lines[-(self.output_area - 3):]
        self._redraw_output()
        
    def show_suggestion(self, analysis: AnalysisResult):
        """Show fix suggestion"""
        self.suggestion = analysis
        self._draw_suggestion_area()
        
    def hide_suggestion(self):
        """Hide suggestion"""
        self.suggestion = None
        self._draw_suggestion_area()
        
    def cleanup(self):
        """Restore terminal"""
        print(f"{self.RESET}\033[?25h", end="")  # Show cursor
        
    def _draw_header(self):
        """Draw header"""
        print(f"\033[1;1H{self.BLUE}{self.BOLD} 🔍 OBSERVE MONITORING {' ' * (self.width - 20)}{self.RESET}")
        
    def _draw_separator(self):
        """Draw separator line"""
        sep_line = self.output_area + 1
        print(f"\033[{sep_line};1H{'─' * self.width}")
        
    def _redraw_output(self):
        """Redraw output section"""
        for i in range(2, self.output_area + 1):
            print(f"\033[{i};1H\033[K", end="")  # Clear line
            
        for i, line in enumerate(self.output_lines):
            if i + 2 <= self.output_area:
                print(f"\033[{i + 2};1H{line[:self.width-1]}", end="")
        print(flush=True)
        
    def _draw_suggestion_area(self):
        """Draw suggestion area"""
        start_line = self.output_area + 2
        
        # Clear suggestion area
        for i in range(start_line, self.height + 1):
            print(f"\033[{i};1H\033[K", end="")
            
        if not self.suggestion:
            print(f"\033[{start_line};1H{self.GRAY}🤖 AI monitoring - no issues detected{self.RESET}")
        else:
            # Show suggestion
            line = start_line
            print(f"\033[{line};1H{self.YELLOW}🔧 FIX SUGGESTION ({self.suggestion.confidence:.0%}){self.RESET}")
            line += 1
            print(f"\033[{line};1H{self.RED}▶ {self.suggestion.summary}{self.RESET}")
            line += 1
            if self.suggestion.fix_strategy:
                print(f"\033[{line};1H{self.BLUE}💡 {self.suggestion.fix_strategy}{self.RESET}")
                line += 1
            line += 1
            print(f"\033[{line};1H{self.GREEN}[Tab/Enter] Accept Fix{self.RESET}  {self.RED}[Esc] Cancel{self.RESET}")
            
        print(flush=True)


class Observer:
    """Main observer"""
    
    def __init__(self, project_path: str = "."):
        self.llm = LLM()
        self.ui = UI()
        self.project_path = os.path.abspath(project_path)
        self.recent_issues = set()  # Simple deduplication
        
    async def run(self, cmd: List[str]) -> int:
        """Run command with monitoring"""
        self.ui.init()
        
        try:
            return await self._monitor_process(cmd)
        finally:
            self.ui.cleanup()
            
    async def _monitor_process(self, cmd: List[str]) -> int:
        """Monitor process execution"""
        # Normalize Python execution to use this interpreter (ensures deps match)
        normalized_cmd = self._normalize_command(cmd)

        self.ui.add_output(f"🚀 {' '.join(normalized_cmd)}")
        self.ui.add_output("─" * 40)
        
        # Start process
        process = await asyncio.create_subprocess_exec(
            *normalized_cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            cwd=self.project_path
        )
        
        output_buffer = []
        
        # Monitor output
        while True:
            line_bytes = await process.stdout.readline()
            if not line_bytes:
                break
                
            line = line_bytes.decode('utf-8', errors='replace').rstrip()
            if line:
                self.ui.add_output(line)
                output_buffer.append(line)
                
                # Analyze recent output
                if len(output_buffer) % 5 == 0:  # Every 5 lines
                    await self._check_for_issues(output_buffer[-10:], cmd)
                    
                # Check for user input
                await self._handle_input()
                
        exit_code = await process.wait()
        
        # Final analysis if failed
        if exit_code != 0 and output_buffer:
            await self._check_for_issues(output_buffer[-20:], cmd)
            
        status = "✅ Success" if exit_code == 0 else f"❌ Failed (exit {exit_code})"
        self.ui.add_output(f"{status}")
        
        # Wait for user input if there's a suggestion
        if self.ui.suggestion:
            while self.ui.suggestion:
                await self._handle_input()
                await asyncio.sleep(0.1)
                
        return exit_code

    def _normalize_command(self, cmd: List[str]) -> List[str]:
        """Ensure Python commands use the current interpreter; handle bare .py files."""
        if not cmd:
            return cmd

        first = cmd[0]
        first_basename = os.path.basename(first)

        # If user ran a Python entry (python/python3/py), use our interpreter
        if first_basename.startswith("python") or first_basename == "py":
            return [sys.executable] + cmd[1:]

        # If user invoked a script directly (e.g., train.py), prepend our interpreter
        if first.endswith('.py'):
            return [sys.executable] + cmd

        return cmd
        
    async def _check_for_issues(self, recent_lines: List[str], cmd: List[str]):
        """Check recent output for issues"""
        if not recent_lines:
            return
            
        output_text = "\n".join(recent_lines)
        command_str = " ".join(cmd)
        
        # Simple deduplication
        issue_key = hash(output_text[:100])
        if issue_key in self.recent_issues:
            return
        self.recent_issues.add(issue_key)
        
        try:
            analysis = self.llm.analyze_output(output_text, command_str, self.project_path)
            
            # Only show suggestions when very confident (95%+)
            if analysis.should_fix and analysis.confidence > 0.95:
                self.ui.show_suggestion(analysis)
                
        except Exception as e:
            print(f"Analysis error: {e}", file=sys.stderr)
            
    async def _handle_input(self):
        """Handle user input for suggestions"""
        if not self.ui.suggestion:
            return
            
        # Check for input (non-blocking)
        import select
        import termios
        import tty
        
        try:
            if select.select([sys.stdin], [], [], 0)[0]:
                # Read raw character in non-blocking mode
                old_settings = termios.tcgetattr(sys.stdin)
                try:
                    tty.setraw(sys.stdin.fileno())
                    char = sys.stdin.read(1)
                    
                    if char == '\t':  # Tab to accept
                        await self._apply_fix()
                        self.ui.hide_suggestion()
                    elif char == '\x1b':  # Escape to cancel
                        self.ui.hide_suggestion()
                    elif char == '\r' or char == '\n':  # Enter to accept (alternative)
                        await self._apply_fix()
                        self.ui.hide_suggestion()
                        
                finally:
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        except (OSError, termios.error):
            # Fallback if terminal input handling fails
            pass
                
    async def _apply_fix(self):
        """Apply the fix using cursor-agent in a new terminal"""
        if not self.ui.suggestion:
            return
            
        self.ui.add_output("🔧 Opening cursor-agent in new terminal...")
        
        # Generate a focused prompt for cursor-agent
        prompt = f"Fix: {self.ui.suggestion.summary}. Strategy: {self.ui.suggestion.fix_strategy or 'Analyze and fix the issue'}"
        
        # Escape the prompt for shell execution
        escaped_prompt = prompt.replace('"', '\\"').replace('$', '\\$')
        
        try:
            # Detect the platform and open appropriate terminal
            import platform
            system = platform.system()
            
            if system == "Darwin":  # macOS
                # Use osascript to open new Terminal window
                terminal_cmd = f'''osascript -e 'tell application "Terminal" to do script "cd {self.project_path} && cursor-agent -p \\"{escaped_prompt}\\""' '''
                subprocess.Popen(terminal_cmd, shell=True)
                
            elif system == "Linux":
                # Try common Linux terminals
                terminals = ["gnome-terminal", "xterm", "konsole", "alacritty", "kitty"]
                cursor_cmd = f'cd "{self.project_path}" && cursor-agent -p "{escaped_prompt}"'
                
                for terminal in terminals:
                    try:
                        if terminal == "gnome-terminal":
                            subprocess.Popen([terminal, "--", "bash", "-c", cursor_cmd])
                        elif terminal == "xterm":
                            subprocess.Popen([terminal, "-e", "bash", "-c", cursor_cmd])
                        else:
                            subprocess.Popen([terminal, "-e", "bash", "-c", cursor_cmd])
                        break
                    except FileNotFoundError:
                        continue
                else:
                    # Fallback: try to run in current terminal
                    subprocess.Popen(["cursor-agent", "-p", prompt], cwd=self.project_path)
                    
            elif system == "Windows":
                # Windows command
                cursor_cmd = f'cd /d "{self.project_path}" && cursor-agent -p "{escaped_prompt}"'
                subprocess.Popen(["cmd", "/c", "start", "cmd", "/k", cursor_cmd])
                
            else:
                # Fallback for unknown systems
                subprocess.Popen(["cursor-agent", "-p", prompt], cwd=self.project_path)
            
            self.ui.add_output("🎯 Cursor-agent launched in new terminal")
            self.ui.add_output("💡 Fix will run while this terminal continues")
            
        except FileNotFoundError:
            self.ui.add_output("❌ cursor-agent not found - install cursor-agent CLI")
        except Exception as e:
            self.ui.add_output(f"❌ Error launching new terminal: {str(e)[:50]}")


async def main():
    """Main entry point"""
    if len(sys.argv) < 2:
        print("Usage: observe <command>")
        print("Example: observe python3 script.py")
        sys.exit(1)
        
    if not os.getenv('OPENAI_API_KEY'):
        print("Error: OPENAI_API_KEY not set")
        sys.exit(1)
        
    cmd = sys.argv[1:]
    observer = Observer()
    
    try:
        exit_code = await observer.run(cmd)
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nInterrupted")
        sys.exit(130)


def cli():
    """Synchronous CLI entry point for packaging."""
    asyncio.run(main())


if __name__ == "__main__":
    asyncio.run(main())