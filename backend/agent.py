
import os
from google.adk.agents.llm_agent import LlmAgent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

# Define the Stdio connection parameters for the local MCP server
stdio_params = StdioServerParameters(
    command="uv",
    args=["run", "python", "mcp_server.py"],
    env={
        "GOOGLE_API_KEY": os.getenv("GOOGLE_API_KEY", ""),
        "PATH": os.getenv("PATH", "")
    }
)

# Create the MCPToolset
mcp_toolset = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=stdio_params
    )
)

# System instruction for the agent
SYSTEM_INSTRUCTION = (
    "You are a GitHub profile analyst and dev card generator. "
    "When a user gives you a GitHub username, you ALWAYS follow this exact sequence: "
    "first call scrape_github, then analyze_profile with the result, "
    "then generate_card_html with all three inputs, then save_card. "
    "Never skip steps. Be enthusiastic about developers' work. "
    "If the profile is private or doesn't exist, say so clearly."
)

# Initialize the ADK Agent
github_card_agent = LlmAgent(
    name="github_card_agent",
    model="gemini-2.5-flash",
    instruction=SYSTEM_INSTRUCTION,
    tools=[mcp_toolset]
)
