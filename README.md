# 🖥️ Tmux MCP Coagulator

## AI Supervision & Control System for Ubuntu Server Orchestration

A Model Context Protocol (MCP) server that enables AI agents (Claude Code) to monitor, supervise, and control tmux sessions system-wide. This is the neural interface for AI-driven software automation on Ubuntu servers.

## 🎯 Purpose

In an environment where multiple Claude Code instances operate autonomously across different tmux sessions, this MCP server provides:

- **Real-time visibility** into all tmux panes across all sessions
- **AI supervision** capabilities to detect when agents veer off-track
- **Intervention tools** to redirect or stop runaway processes
- **Historical tracking** of pane content changes
- **Cross-agent coordination** through shared tmux awareness

## 🚀 What It Does

### System-Wide Tmux Monitoring
- Discovers ALL tmux sessions, windows, and panes automatically
- Captures pane content in real-time (configurable polling rate)
- Tracks command execution, working directories, and pane dimensions
- Maintains historical records with SQLite persistence

### AI Agent Supervision
- Allows Claude Code instances to "see" what's happening in other terminals
- Detects when AI agents are going off requirements or stuck in loops
- Provides intervention capability (send Escape key, custom commands)
- Enables multi-agent coordination through shared terminal awareness

### Software Factory Integration
- Powers the AI software factory by providing terminal-level orchestration
- Enables Claude instances to spawn tasks in specific panes
- Facilitates autonomous development workflows
- Supports the Tmux-Orchestrator ecosystem for AI team management

## 🛠️ Architecture

```
┌─────────────────────────────────────────────┐
│         Claude Code Instances               │
│    (Multiple AI Agents Running)             │
└────────────┬────────────────────────────────┘
             │ MCP Protocol (stdio)
┌────────────▼────────────────────────────────┐
│         Tmux MCP Server                     │
│  ┌──────────────┐  ┌──────────────┐        │
│  │ Tools/       │  │ Resources/   │        │
│  │ Commands     │  │ Monitoring   │        │
│  └──────┬───────┘  └──────┬───────┘        │
│         │                  │                │
│  ┌──────▼──────────────────▼───────┐       │
│  │     Tmux Operations Layer       │       │
│  │  (libtmux / subprocess calls)   │       │
│  └──────────────┬──────────────────┘       │
│                 │                           │
│  ┌──────────────▼──────────────────┐       │
│  │    SQLite Database              │       │
│  │  (Historical tracking)          │       │
│  └──────────────────────────────────┘       │
└─────────────────────────────────────────────┘
                 │
┌────────────────▼────────────────────────────┐
│          System Tmux Sessions               │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐      │
│  │Session 1│ │Session 2│ │Session N│      │
│  └─────────┘ └─────────┘ └─────────┘      │
└─────────────────────────────────────────────┘
```

## 📦 Installation

### Prerequisites
- Ubuntu Server (tested on 22.04+)
- Python 3.10+
- tmux installed and running
- Claude Code CLI installed

### Setup

1. Clone the repository:
```bash
git clone git@github.com:williavs/tmux-mcp-coag.git
cd tmux-mcp-coag
```

2. Create virtual environment and install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install mcp
```

3. Add to Claude Code (global user config):
```bash
claude mcp add tmux-monitor --scope user -- /path/to/tmux-mcp-coag/venv/bin/python /path/to/tmux-mcp-coag/src/__main__.py
```

4. Verify connection:
```bash
# In any Claude Code session, run:
/mcp
# Should show: tmux-monitor: Connected
```

## 🔧 MCP Tools Available

### `list_all_panes`
Lists all tmux panes across all sessions with metadata.

### `capture_pane_content(pane_id, num_lines)`
Captures current or historical content from a specific pane.

### `send_escape(pane_id)`
Sends Escape key to interrupt a runaway process.

### `send_keys(pane_id, keys)`
Sends arbitrary key sequences to a pane.

### `start_monitoring() / stop_monitoring()`
Controls background monitoring and persistence.

### `search_panes(query)`
Searches across all pane content for specific text.

## 📊 MCP Resources

- `tmux://sessions` - List of all active tmux sessions
- `tmux://panes` - All panes with current status
- `tmux://pane/{id}/content` - Latest content for specific pane
- `tmux://pane/{id}/history` - Historical content with timestamps

## 🏭 Use Cases in AI Software Factory

### 1. Multi-Agent Coordination
Multiple Claude instances can coordinate by seeing what others are doing in real-time.

### 2. Runaway Process Detection
When an AI agent gets stuck in a loop or goes off-track, another agent can intervene.

### 3. Autonomous Development Workflows
AI agents can spawn terminals, run tests, monitor outputs, and react to results.

### 4. System-Wide Awareness
Any Claude instance can query what's happening anywhere in the system.

### 5. Debugging & Troubleshooting
AI agents can examine error outputs in other panes to provide assistance.

## 🔒 Security Considerations

- Runs with user permissions only
- No sudo/root access by design
- All operations logged to `logs/tmux-mcp.log`
- Read-only by default, write operations require explicit tool calls

## 🤝 Integration with Tmux-Orchestrator

This MCP server is designed to work seamlessly with the Tmux-Orchestrator system, providing:
- Terminal visibility for orchestrated AI teams
- Cross-pane communication for agent coordination
- Supervision layer for autonomous operations
- Foundation for the AI software factory

## 📈 Performance

- Lightweight SQLite storage with deduplication
- Configurable polling rates (default: 1Hz)
- Async operation for non-blocking queries
- Efficient stdio transport for Claude Code integration

## 🐛 Troubleshooting

### MCP Not Connecting
1. Check logs: `tail -f logs/tmux-mcp.log`
2. Verify tmux is running: `tmux ls`
3. Test manually: `echo '{"jsonrpc": "2.0", "method": "initialize", "params": {"capabilities": {}}, "id": 1}' | python src/__main__.py`

### Permission Issues
- Ensure the venv Python has execute permissions
- Check tmux socket permissions

## 📝 License

MIT License - See LICENSE.md

## 🙏 Acknowledgments

- Built on top of the MCP protocol by Anthropic
- Inspired by the need for AI supervision in autonomous development
- Part of the larger AI Software Factory ecosystem

---

**Built for the age of AI-driven development** 🚀