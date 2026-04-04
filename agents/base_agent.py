import os
import json
from datetime import datetime, timezone
import abc
from logs.logger import log_action

class BaseAgent(abc.ABC):
    """
    OpenClaw-Compatible Base Agent.
    Implements the core Agent-Skill-SkillHub pattern required for the hackathon.
    """
    def __init__(self, name: str, role: str):
        self.name = name
        self.role = role
        self.skills = {}

    def register_skill(self, skill_name: str, skill_func):
        self.skills[skill_name] = skill_func

    def execute_tool(self, tool_name: str, arguments: dict):
        """Execute a tool/skill, with a built-in hook for intent middleware."""
        # This mirrors the 'Tool Intercept' requirement
        print(f"[{self.name}] Attempting tool call: {tool_name}")
        
        # In a real OpenClaw system, this would trigger ArmorClaw/Middleware
        from enforcement.intent_middleware import process_intent
        
        # Prepare tool arguments with name
        arguments["_tool_name"] = tool_name
        
        return process_intent(arguments)

class Skill(abc.ABC):
    """Base class for any tool an agent can use."""
    @abc.abstractmethod
    def run(self, **kwargs):
        pass

    @abc.abstractmethod
    def get_definition(self):
        """Returns the JSON schema for the skill."""
        pass
