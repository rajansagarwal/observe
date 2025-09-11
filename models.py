"""
Simple LLM client for cursor-observe
"""

import os
import json
from dataclasses import dataclass
from typing import Optional, Dict, Any
from openai import OpenAI
from dotenv import load_dotenv


@dataclass
class AnalysisResult:
    """Result from LLM analysis"""
    is_significant: bool
    confidence: float
    summary: str
    fix_strategy: Optional[str]
    should_fix: bool


class LLM:
    """Simple OpenAI client for observe"""
    
    def __init__(self):
        # Try to load .env from current directory and project root
        load_dotenv()  # Try current directory
        
        # Also try the directory where observe.py is located
        observe_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env_path = os.path.join(observe_dir, '.env')
        if os.path.exists(env_path):
            load_dotenv(env_path)
            
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment or .env files")
        
        self.client = OpenAI(api_key=api_key)
    
    def analyze_output(self, terminal_output: str, command: str, project_context: str = ".") -> AnalysisResult:
        """Analyze terminal output for issues"""
        
        # Try to detect what file is being executed
        file_context = ""
        if "python" in command.lower():
            parts = command.split()
            for i, part in enumerate(parts):
                if part.endswith('.py'):
                    file_context = f"Python script: {part}"
                    break
        elif "npm" in command.lower():
            file_context = "Node.js project"
        elif "make" in command.lower():
            file_context = "Build system (Makefile)"
            
        prompt = f"""You are an expert developer analyzing terminal output for actionable issues.

Command executed: {command}
Project context: {project_context}
{file_context}

Terminal output:
{terminal_output}

Analyze this output carefully. Look for:
- Actual errors that prevent functionality (not just warnings)
- Subtle issues buried in logs (memory leaks, performance degradation, resource exhaustion)
- Critical system failures hidden among normal logs
- Test failures with clear root causes
- Build/deployment issues with specific fixes needed

Be VERY conservative. Only suggest fixes when you are 95%+ confident about:
1. The exact nature of the problem
2. A specific, actionable solution
3. That this is a real issue (not noise/info)

Respond with JSON:
{{
  "is_significant": true/false,
  "confidence": 0.0-1.0,
  "summary": "precise issue description",
  "fix_strategy": "specific fix steps or null",
  "should_fix": true/false
}}"""

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=300
            )
            
            content = response.choices[0].message.content
            
            # Strip markdown code blocks if present
            if content.startswith("```json"):
                content = content[7:]  # Remove ```json
            if content.endswith("```"):
                content = content[:-3]  # Remove ```
            content = content.strip()
            
            result = json.loads(content)
            
            return AnalysisResult(
                is_significant=result["is_significant"],
                confidence=result["confidence"],
                summary=result["summary"],
                fix_strategy=result.get("fix_strategy"),
                should_fix=result["should_fix"]
            )
            
        except Exception as e:
            return AnalysisResult(
                is_significant=False,
                confidence=0.0,
                summary="Analysis failed",
                fix_strategy=None,
                should_fix=False
            )
    
    def generate_fix_prompt(self, issue: str, context: str, strategy: str, project_path: str) -> str:
        """Generate cursor-agent prompt for fixing"""
        
        return f"""Fix this issue in the codebase:

Issue: {issue}
Context: {context}
Strategy: {strategy}

Requirements:
1. Find and fix the root cause
2. Make minimal changes
3. Ensure it doesn't break other code
4. Test the fix if possible

Project: {project_path}"""