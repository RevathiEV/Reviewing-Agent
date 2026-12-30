"""
Autonomous AI Agent Core
Handles code analysis, issue detection, and intelligent suggestions
"""

import ast
import json
import re
import logging
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    OpenAI = None

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    anthropic = None

from app.core.config import settings
from app.ai.openai_utils import create_chat_completion


class IssueType(Enum):
    """Issue type enumeration"""
    BUG = "bug"
    SECURITY = "security"
    PERFORMANCE = "performance"
    STYLE = "style"
    BEST_PRACTICE = "best_practice"


class Severity(Enum):
    """Severity level enumeration"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class CodeIssue:
    """Represents a code issue"""
    issue_type: IssueType
    severity: Severity
    line_number: int
    message: str
    suggestion: str
    code_snippet: Optional[str] = None


class CodeMindAgent:
    """Autonomous AI Agent for code analysis"""
    
    def __init__(self):
        self.openai_client = None
        self.anthropic_client = None
        self.preferred_provider = settings.PREFERRED_AI_PROVIDER.lower()
        
        # Initialize OpenAI client (only if API key is provided and not empty)
        if OPENAI_AVAILABLE and settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip() and OpenAI:
            try:
                client_options = {"api_key": settings.OPENAI_API_KEY}
                if settings.OPENAI_BASE_URL.strip():
                    client_options["base_url"] = settings.OPENAI_BASE_URL.strip()
                self.openai_client = OpenAI(**client_options)
            except Exception as e:
                print(f"Warning: Failed to initialize OpenAI client: {str(e)}")
                self.openai_client = None
        
        # Initialize Anthropic client (only if API key is provided and not empty)
        if ANTHROPIC_AVAILABLE and settings.ANTHROPIC_API_KEY and settings.ANTHROPIC_API_KEY.strip() and anthropic:
            try:
                self.anthropic_client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            except Exception as e:
                print(f"Warning: Failed to initialize Anthropic client: {str(e)}")
                self.anthropic_client = None
    
    def analyze_code(self, code: str, language: str = "python", ai_model: Optional[str] = None, ai_provider: Optional[str] = None) -> Dict[str, Any]:
        """
        Analyze code and return comprehensive results
        
        Args:
            code: Source code to analyze
            language: Programming language
            
        Returns:
            Dictionary with analysis results
        """
        issues = []
        
        # Language-specific analysis
        if language.lower() == "python":
            issues.extend(self._analyze_python(code))
        else:
            issues.extend(self._analyze_generic(code, language))
        
        # AI-assisted checks are optional. Preserve local rule-based findings if
        # the provider is unavailable, and report the provider state explicitly.
        ai_disabled = ai_provider is not None and ai_provider.lower() in {"none", "off", "local"}
        ai_status = (
            "disabled" if ai_disabled
            else "completed" if (self.openai_client or self.anthropic_client)
            else "not_configured"
        )
        ai_error = None
        try:
            ai_issues = self._ai_analyze(code, language, ai_model, ai_provider)
        except Exception as exc:
            ai_issues = []
            ai_status = "unavailable"
            ai_error = str(exc)
        issues.extend(ai_issues)
        
        # Calculate quality score
        quality_score = self._calculate_quality_score(issues)
        
        return {
            "issues": [self._issue_to_dict(issue) for issue in issues],
            "quality_score": quality_score,
            "total_issues": len(issues),
            "issues_by_type": self._group_issues_by_type(issues),
            "issues_by_severity": self._group_issues_by_severity(issues),
            "ai_status": ai_status,
            "ai_error": ai_error
        }
    
    def _analyze_python(self, code: str) -> List[CodeIssue]:
        """Python-specific code analysis"""
        issues = []
        
        try:
            tree = ast.parse(code)
            
            # Check for common issues
            for node in ast.walk(tree):
                # Check for bare except
                if isinstance(node, ast.ExceptHandler) and node.type is None:
                    issues.append(CodeIssue(
                        issue_type=IssueType.BUG,
                        severity=Severity.HIGH,
                        line_number=node.lineno,
                        message="Bare except clause catches all exceptions, including system exits",
                        suggestion="Specify exception types: except ValueError as e:"
                    ))
                
                # Check for unused variables (future enhancement)
                # if isinstance(node, ast.Assign):
                #     for target in node.targets:
                #         if isinstance(target, ast.Name):
                #             # Check if variable is used elsewhere
                #             pass
                
        except SyntaxError as e:
            issues.append(CodeIssue(
                issue_type=IssueType.BUG,
                severity=Severity.CRITICAL,
                line_number=e.lineno or 0,
                message=f"Syntax error: {e.msg}",
                suggestion="Fix syntax error"
            ))
        
        # Security checks
        security_patterns = [
            (r'eval\s*\(', "Use of eval() is dangerous", IssueType.SECURITY, Severity.CRITICAL),
            (r'exec\s*\(', "Use of exec() is dangerous", IssueType.SECURITY, Severity.CRITICAL),
            (r'__import__\s*\(', "Use of __import__() is dangerous", IssueType.SECURITY, Severity.HIGH),
            (r'password\s*=\s*["\']', "Hardcoded password detected", IssueType.SECURITY, Severity.CRITICAL),
            (r'api_key\s*=\s*["\']', "Hardcoded API key detected", IssueType.SECURITY, Severity.CRITICAL),
        ]
        
        for line_num, line in enumerate(code.split('\n'), 1):
            for pattern, message, issue_type, severity in security_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    issues.append(CodeIssue(
                        issue_type=issue_type,
                        severity=severity,
                        line_number=line_num,
                        message=message,
                        suggestion="Use environment variables or secure configuration management"
                    ))
        
        # Performance checks
        perf_patterns = [
            (r'\.append\s*\([^)]*\)\s*$', "Consider list comprehension for better performance", IssueType.PERFORMANCE, Severity.LOW),
        ]
        
        for line_num, line in enumerate(code.split('\n'), 1):
            for pattern, message, issue_type, severity in perf_patterns:
                if re.search(pattern, line):
                    issues.append(CodeIssue(
                        issue_type=issue_type,
                        severity=severity,
                        line_number=line_num,
                        message=message,
                        suggestion="Use list comprehension: [x for x in iterable]"
                    ))
        
        return issues
    
    def _analyze_generic(self, code: str, language: str) -> List[CodeIssue]:
        """Generic code analysis for non-Python languages"""
        issues = []
        
        # Common security patterns
        security_patterns = [
            (r'password\s*=\s*["\']', "Hardcoded password detected", IssueType.SECURITY, Severity.CRITICAL),
            (r'api_key\s*=\s*["\']', "Hardcoded API key detected", IssueType.SECURITY, Severity.CRITICAL),
            (r'apiKey\s*=\s*["\']', "Hardcoded API key detected", IssueType.SECURITY, Severity.CRITICAL),
            (r'secret\s*=\s*["\']', "Hardcoded secret detected", IssueType.SECURITY, Severity.CRITICAL),
        ]
        
        # Java-specific patterns
        if language.lower() == "java":
            java_security_patterns = [
                (r'String\s+\w*[Pp]assword\s*=\s*["\']', "Hardcoded password detected", IssueType.SECURITY, Severity.CRITICAL),
                (r'String\s+\w*[Aa]pi[Kk]ey\s*=\s*["\']', "Hardcoded API key detected", IssueType.SECURITY, Severity.CRITICAL),
                (r'System\.getProperty\s*\([^)]*\)\s*==\s*null', "Potential null pointer exception", IssueType.BUG, Severity.HIGH),
                (r'\.equals\s*\([^)]*\)\s*==\s*true', "Redundant boolean comparison", IssueType.STYLE, Severity.LOW),
            ]
            security_patterns.extend(java_security_patterns)
            
            # Java-specific best practices
            for line_num, line in enumerate(code.split('\n'), 1):
                # Check for missing null checks
                if re.search(r'\.\w+\s*\([^)]*\)', line) and 'if' not in line.lower() and 'null' not in line.lower():
                    if re.search(r'String\s+\w+\s*=\s*\w+\.', line):
                        issues.append(CodeIssue(
                            issue_type=IssueType.BEST_PRACTICE,
                            severity=Severity.MEDIUM,
                            line_number=line_num,
                            message="Consider null check before method call",
                            suggestion="Add null check: if (obj != null) { ... }"
                        ))
                
                # Check for raw types
                if re.search(r'List\s+\w+\s*=', line) and '<' not in line:
                    issues.append(CodeIssue(
                        issue_type=IssueType.BEST_PRACTICE,
                        severity=Severity.LOW,
                        line_number=line_num,
                        message="Using raw type instead of generic",
                        suggestion="Use generic type: List<String> list = new ArrayList<>();"
                    ))
        
        for line_num, line in enumerate(code.split('\n'), 1):
            for pattern, message, issue_type, severity in security_patterns:
                if re.search(pattern, line, re.IGNORECASE):
                    issues.append(CodeIssue(
                        issue_type=issue_type,
                        severity=severity,
                        line_number=line_num,
                        message=message,
                        suggestion="Use environment variables or secure configuration"
                    ))
        
        return issues
    
    def _ai_analyze(self, code: str, language: str, model: Optional[str] = None, provider: Optional[str] = None) -> List[CodeIssue]:
        """AI-powered code analysis using best available model"""
        if provider is not None and provider.lower() in {"none", "off", "local"}:
            return []

        if model and provider:
            provider_name = provider.lower()
            if provider_name == "openai" and self.openai_client:
                return self._analyze_with_openai(code, language, model)
            if provider_name == "anthropic" and self.anthropic_client:
                return self._analyze_with_claude(code, language, model)
            raise RuntimeError(f"The selected AI provider '{provider}' has no configured API key.")

        if not self.openai_client and not self.anthropic_client:
            return []

        providers = (
            [("anthropic", self._analyze_with_claude), ("openai", self._analyze_with_openai)]
            if self.preferred_provider == "anthropic"
            else [("openai", self._analyze_with_openai), ("anthropic", self._analyze_with_claude)]
        )
        errors = []
        for provider_name, analyze in providers:
            client_available = self.anthropic_client if provider_name == "anthropic" else self.openai_client
            if not client_available:
                continue
            try:
                return analyze(code, language, model)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise RuntimeError(f"AI code analysis failed: {errors[-1]}") from errors[-1]
        return []
    
    def _analyze_with_openai(self, code: str, language: str, model: Optional[str] = None) -> List[CodeIssue]:
        """Analyze code using OpenAI (GPT-4o/GPT-4 Turbo)"""
        issues = []
        
        prompt = f"""Review this {language} code for concrete, verifiable defects. Report only findings supported by the supplied code. Do not invent vulnerabilities or report general refactoring preferences. If there are no concrete findings, return an empty array.

Return ONLY valid JSON, with no Markdown fences or other text, in this exact shape:
[{{"issue_type":"bug|security|performance|style|best_practice","severity":"critical|high|medium|low","line_number":1,"message":"brief concrete finding","suggestion":"specific fix"}}]

Use a real 1-based line number from the supplied source. Keep each message and suggestion to one or two sentences. Do not include the source code in the response.

SOURCE ({language}):
{code}"""

        # Use provided model or fallback to default
        model_to_use = model or settings.OPENAI_MODEL
        
        # Log AI request
        logger.info("=" * 80)
        logger.info("🤖 AI REQUEST - OpenAI Code Analysis")
        logger.info(f"   Model: {model_to_use}")
        logger.info(f"   Language: {language}")
        logger.info(f"   Code Length: {len(code)} characters")
        logger.info(f"   Prompt Length: {len(prompt)} characters")
        logger.info(f"   Temperature: 0.2")
        logger.info(f"   Max Tokens: 2000")
        logger.debug(f"   Prompt Preview: {prompt[:200]}...")
        start_time = time.time()
        
        try:
            response = create_chat_completion(
                self.openai_client,
                model_to_use,
                [
                    {"role": "system", "content": "You are a careful code reviewer. Only report defects directly supported by the supplied source. Return only the requested JSON array. When unsure, omit the finding."},
                    {"role": "user", "content": prompt}
                ],
                max_output_tokens=2000,
                temperature=0.2,
            )
            
            elapsed_time = time.time() - start_time
            
            # Log AI response
            ai_text = response.choices[0].message.content
            logger.info("✅ AI RESPONSE - OpenAI Code Analysis")
            logger.info(f"   Response Time: {elapsed_time:.2f}s")
            logger.info(f"   Response Length: {len(ai_text)} characters")
            
            # Log token usage if available
            if hasattr(response, 'usage'):
                usage = response.usage
                logger.info(f"   Tokens - Prompt: {usage.prompt_tokens if hasattr(usage, 'prompt_tokens') else 'N/A'}, "
                          f"Completion: {usage.completion_tokens if hasattr(usage, 'completion_tokens') else 'N/A'}, "
                          f"Total: {usage.total_tokens if hasattr(usage, 'total_tokens') else 'N/A'}")
            
            logger.debug(f"   Response Preview: {ai_text[:300]}...")
            logger.info("=" * 80)
            
            # Enhanced parsing of AI response
            issues.extend(self._parse_ai_response(ai_text, code))
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ AI REQUEST FAILED - OpenAI Code Analysis")
            logger.error(f"   Error: {str(e)}")
            logger.error(f"   Response Time: {elapsed_time:.2f}s")
            logger.error("=" * 80)
            raise
        
        return issues
    
    def _analyze_with_claude(self, code: str, language: str, model: Optional[str] = None) -> List[CodeIssue]:
        """Analyze code using Anthropic Claude (Claude 3.5 Sonnet)"""
        issues = []
        
        prompt = f"""Analyze the following {language} code and identify issues. Return a structured response with:
1. Potential bugs (with line numbers if possible)
2. Security vulnerabilities
3. Performance issues
4. Code style improvements
5. Best practice violations

For each issue, provide:
- Type (bug/security/performance/style/best_practice)
- Severity (critical/high/medium/low)
- Line number (if applicable)
- Message (brief description)
- Suggestion (specific fix recommendation)

Code:
```{language}
{code}
```

Provide specific, actionable suggestions in a clear format."""

        # Use provided model or fallback to default
        model_to_use = model or settings.ANTHROPIC_MODEL
        
        # Log AI request
        logger.info("=" * 80)
        logger.info("🤖 AI REQUEST - Anthropic Claude Code Analysis")
        logger.info(f"   Model: {model_to_use}")
        logger.info(f"   Language: {language}")
        logger.info(f"   Code Length: {len(code)} characters")
        logger.info(f"   Prompt Length: {len(prompt)} characters")
        logger.info(f"   Temperature: 0.2")
        logger.info(f"   Max Tokens: 2000")
        logger.debug(f"   Prompt Preview: {prompt[:200]}...")
        start_time = time.time()
        
        try:
            message = self.anthropic_client.messages.create(
                model=model_to_use,
                max_tokens=2000,
                temperature=0.2,
                system="You are an expert code reviewer and security analyst. Analyze code thoroughly and provide specific, actionable feedback.",
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            elapsed_time = time.time() - start_time
            
            # Log AI response
            ai_text = message.content[0].text
            logger.info("✅ AI RESPONSE - Anthropic Claude Code Analysis")
            logger.info(f"   Response Time: {elapsed_time:.2f}s")
            logger.info(f"   Response Length: {len(ai_text)} characters")
            
            # Log token usage if available
            if hasattr(message, 'usage'):
                usage = message.usage
                logger.info(f"   Tokens - Input: {usage.input_tokens if hasattr(usage, 'input_tokens') else 'N/A'}, "
                          f"Output: {usage.output_tokens if hasattr(usage, 'output_tokens') else 'N/A'}")
            
            logger.debug(f"   Response Preview: {ai_text[:300]}...")
            logger.info("=" * 80)
            
            # Enhanced parsing of AI response
            issues.extend(self._parse_ai_response(ai_text, code))
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ AI REQUEST FAILED - Anthropic Claude Code Analysis")
            logger.error(f"   Error: {str(e)}")
            logger.error(f"   Response Time: {elapsed_time:.2f}s")
            logger.error("=" * 80)
            raise
        
        return issues
    
    def _parse_ai_response(self, ai_text: str, code: str) -> List[CodeIssue]:
        """Parse only explicit, line-addressed JSON findings; never infer issues from keywords."""
        text = ai_text.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, TypeError):
            logger.warning("AI review response was not valid JSON; ignoring unstructured findings")
            return []

        if isinstance(parsed, dict):
            parsed = parsed.get("issues", [])
        if not isinstance(parsed, list):
            return []

        line_count = len(code.splitlines())
        issues: List[CodeIssue] = []
        for item in parsed:
            if not isinstance(item, dict):
                continue
            try:
                issue_type = IssueType(str(item.get("issue_type", "")).lower())
                severity = Severity(str(item.get("severity", "")).lower())
                line_number = int(item.get("line_number"))
            except (ValueError, TypeError):
                continue
            message = str(item.get("message", "")).strip()
            suggestion = str(item.get("suggestion", "")).strip()
            if not message or not suggestion or not 1 <= line_number <= line_count:
                continue
            issues.append(CodeIssue(
                issue_type=issue_type,
                severity=severity,
                line_number=line_number,
                message=message[:500],
                suggestion=suggestion[:1000],
                code_snippet=code.splitlines()[line_number - 1][:500],
            ))
        return issues
    
    def _mock_ai_analysis(self, code: str, language: str) -> List[CodeIssue]:
        """Mock AI analysis for demo purposes"""
        issues = []
        
        # Simulate AI finding issues
        if len(code) > 500:
            issues.append(CodeIssue(
                issue_type=IssueType.BEST_PRACTICE,
                severity=Severity.LOW,
                line_number=1,
                message="Consider breaking this into smaller functions",
                suggestion="Functions should ideally be under 50 lines for better maintainability"
            ))
        
        if "TODO" in code or "FIXME" in code:
            issues.append(CodeIssue(
                issue_type=IssueType.BEST_PRACTICE,
                severity=Severity.LOW,
                line_number=1,
                message="TODO/FIXME comments found",
                suggestion="Address pending tasks or remove outdated comments"
            ))
        
        return issues
    
    def _calculate_quality_score(self, issues: List[CodeIssue]) -> float:
        """Calculate code quality score (0-100)"""
        if not issues:
            return 100.0
        
        severity_weights = {
            Severity.CRITICAL: 20,
            Severity.HIGH: 10,
            Severity.MEDIUM: 5,
            Severity.LOW: 1
        }
        
        total_penalty = sum(severity_weights.get(issue.severity, 0) for issue in issues)
        score = max(0, 100 - total_penalty)
        
        return round(score, 2)
    
    def _group_issues_by_type(self, issues: List[CodeIssue]) -> Dict[str, int]:
        """Group issues by type"""
        grouped = {}
        for issue in issues:
            issue_type = issue.issue_type.value
            grouped[issue_type] = grouped.get(issue_type, 0) + 1
        return grouped
    
    def _group_issues_by_severity(self, issues: List[CodeIssue]) -> Dict[str, int]:
        """Group issues by severity"""
        grouped = {}
        for issue in issues:
            severity = issue.severity.value
            grouped[severity] = grouped.get(severity, 0) + 1
        return grouped
    
    def _issue_to_dict(self, issue: CodeIssue) -> Dict[str, Any]:
        """Convert CodeIssue to dictionary"""
        return {
            "issue_type": issue.issue_type.value,
            "severity": issue.severity.value,
            "line_number": issue.line_number,
            "message": issue.message,
            "suggestion": issue.suggestion,
            "code_snippet": issue.code_snippet
        }
    
    def suggest_fix(self, code: str, issue: CodeIssue, language: str = "python") -> str:
        """Generate a suggested fix for an issue"""
        # Try preferred provider first
        if self.preferred_provider == "anthropic" and self.anthropic_client:
            try:
                return self._suggest_fix_with_claude(code, issue, language)
            except:
                if self.openai_client:
                    try:
                        return self._suggest_fix_with_openai(code, issue, language)
                    except:
                        pass
        elif self.openai_client:
            try:
                return self._suggest_fix_with_openai(code, issue, language)
            except:
                if self.anthropic_client:
                    try:
                        return self._suggest_fix_with_claude(code, issue, language)
                    except:
                        pass
        
        # Fallback
        return f"# Fixed: {issue.suggestion}\n{code}"
    
    def _suggest_fix_with_openai(self, code: str, issue: CodeIssue, language: str) -> str:
        """Get fix suggestion using OpenAI"""
        prompt = f"""Given this {language} code and issue, provide a fixed version:

Original Code:
```{language}
{code}
```

Issue: {issue.message}
Line: {issue.line_number}
Suggestion: {issue.suggestion}

Provide the fixed code with explanation:"""

        # Log AI request
        logger.info("=" * 80)
        logger.info("🤖 AI REQUEST - OpenAI Fix Suggestion")
        logger.info(f"   Model: {settings.OPENAI_MODEL}")
        logger.info(f"   Language: {language}")
        logger.info(f"   Issue: {issue.message}")
        logger.info(f"   Line: {issue.line_number}")
        start_time = time.time()
        
        try:
            response = create_chat_completion(
                self.openai_client,
                settings.OPENAI_MODEL,
                [
                    {"role": "system", "content": "You are an expert code fixer. Provide clean, correct, production-ready code."},
                    {"role": "user", "content": prompt}
                ],
                max_output_tokens=2000,
                temperature=0.2,
            )
            
            elapsed_time = time.time() - start_time
            fix_suggestion = response.choices[0].message.content
            
            logger.info("✅ AI RESPONSE - OpenAI Fix Suggestion")
            logger.info(f"   Response Time: {elapsed_time:.2f}s")
            logger.info(f"   Suggestion Length: {len(fix_suggestion)} characters")
            logger.debug(f"   Suggestion Preview: {fix_suggestion[:200]}...")
            logger.info("=" * 80)
            
            return fix_suggestion
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ AI REQUEST FAILED - OpenAI Fix Suggestion")
            logger.error(f"   Error: {str(e)}")
            logger.error(f"   Response Time: {elapsed_time:.2f}s")
            logger.error("=" * 80)
            raise
    
    def _suggest_fix_with_claude(self, code: str, issue: CodeIssue, language: str) -> str:
        """Get fix suggestion using Claude"""
        prompt = f"""Given this {language} code and issue, provide a fixed version:

Original Code:
```{language}
{code}
```

Issue: {issue.message}
Line: {issue.line_number}
Suggestion: {issue.suggestion}

Provide the fixed code with explanation:"""

        # Log AI request
        logger.info("=" * 80)
        logger.info("🤖 AI REQUEST - Anthropic Claude Fix Suggestion")
        logger.info(f"   Model: {settings.ANTHROPIC_MODEL}")
        logger.info(f"   Language: {language}")
        logger.info(f"   Issue: {issue.message}")
        logger.info(f"   Line: {issue.line_number}")
        start_time = time.time()
        
        try:
            message = self.anthropic_client.messages.create(
                model=settings.ANTHROPIC_MODEL,
                max_tokens=2000,
                temperature=0.2,
                system="You are an expert code fixer. Provide clean, correct, production-ready code.",
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            elapsed_time = time.time() - start_time
            fix_suggestion = message.content[0].text
            
            logger.info("✅ AI RESPONSE - Anthropic Claude Fix Suggestion")
            logger.info(f"   Response Time: {elapsed_time:.2f}s")
            logger.info(f"   Suggestion Length: {len(fix_suggestion)} characters")
            logger.debug(f"   Suggestion Preview: {fix_suggestion[:200]}...")
            logger.info("=" * 80)
            
            return fix_suggestion
            
        except Exception as e:
            elapsed_time = time.time() - start_time
            logger.error(f"❌ AI REQUEST FAILED - Anthropic Claude Fix Suggestion")
            logger.error(f"   Error: {str(e)}")
            logger.error(f"   Response Time: {elapsed_time:.2f}s")
            logger.error("=" * 80)
            raise

