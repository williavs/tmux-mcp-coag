#!/usr/bin/env python3
"""
Tmux MCP Server - Main server implementation with exact stdio pattern
"""

import asyncio
import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from mcp.server import NotificationOptions, Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import (
    Resource,
    Tool,
    TextContent,
    ImageContent,
    EmbeddedResource,
)

from tmux_ops import TmuxOperations
from system_ops import SystemOps

logger = logging.getLogger(__name__)

class TmuxMCPServer:
    """Tmux MCP Server with monitoring capabilities."""
    
    def __init__(self):
        self.server = Server("tmux-mcp")
        self.tmux_ops = TmuxOperations()
        self.system_ops = SystemOps()
        self.monitoring_task: Optional[asyncio.Task] = None
        self.monitoring_active = False
        self._setup_handlers()
        
    def _setup_handlers(self):
        """Setup MCP server handlers."""
        
        @self.server.list_resources()
        async def handle_list_resources() -> List[Resource]:
            """List available tmux resources."""
            logger.info("Listing tmux resources")
            
            resources = []
            
            # Sessions resource
            resources.append(Resource(
                uri="tmux://sessions",
                name="Tmux Sessions",
                description="List of all tmux sessions",
                mimeType="application/json"
            ))
            
            # Panes resource  
            resources.append(Resource(
                uri="tmux://panes", 
                name="Tmux Panes",
                description="List of all tmux panes across sessions",
                mimeType="application/json"
            ))
            
            # Individual pane content resources
            panes = await self.tmux_ops.list_all_panes()
            for pane in panes:
                pane_id = pane.get('pane_id', '').replace('%', '')
                if pane_id:
                    resources.append(Resource(
                        uri=f"tmux://pane/{pane_id}/content",
                        name=f"Pane {pane_id} Content",
                        description=f"Current content of tmux pane {pane_id}",
                        mimeType="text/plain"
                    ))
            
            return resources
        
        @self.server.read_resource()
        async def handle_read_resource(uri: str) -> str:
            """Read tmux resource content."""
            logger.info(f"Reading resource: {uri}")
            
            if uri == "tmux://sessions":
                sessions = await self.tmux_ops.list_sessions()
                return json.dumps(sessions, indent=2)
                
            elif uri == "tmux://panes":
                panes = await self.tmux_ops.list_all_panes()
                return json.dumps(panes, indent=2)
                
            elif uri.startswith("tmux://pane/") and uri.endswith("/content"):
                # Extract pane ID from URI
                pane_id = uri.replace("tmux://pane/", "").replace("/content", "")
                content = await self.tmux_ops.capture_pane_content(f"%{pane_id}")
                return content
                
            else:
                raise ValueError(f"Unknown resource URI: {uri}")
        
        @self.server.list_tools()
        async def handle_list_tools() -> List[Tool]:
            """List available tmux tools."""
            logger.info("Listing tmux tools")
            
            return [
                Tool(
                    name="list_all_panes",
                    description="List all tmux panes across all sessions",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="capture_pane_content", 
                    description="Capture current content of a specific tmux pane",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "pane_id": {
                                "type": "string",
                                "description": "Tmux pane ID (e.g., '%0', '%1')"
                            }
                        },
                        "required": ["pane_id"],
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="get_pane_history",
                    description="Get historical content for a tmux pane from SQLite storage",
                    inputSchema={
                        "type": "object", 
                        "properties": {
                            "pane_id": {
                                "type": "string",
                                "description": "Tmux pane ID (e.g., '%0', '%1')"
                            },
                            "limit": {
                                "type": "integer",
                                "description": "Maximum number of history entries to return",
                                "default": 10
                            }
                        },
                        "required": ["pane_id"],
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="send_escape",
                    description="Send escape key to a tmux pane",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "pane_id": {
                                "type": "string", 
                                "description": "Tmux pane ID (e.g., '%0', '%1')"
                            }
                        },
                        "required": ["pane_id"],
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="send_keys",
                    description="Send keys to a tmux pane",
                    inputSchema={
                        "type": "object",
                        "properties": {
                            "pane_id": {
                                "type": "string",
                                "description": "Tmux pane ID (e.g., '%0', '%1')"
                            },
                            "keys": {
                                "type": "string", 
                                "description": "Keys to send to the pane"
                            },
                            "enter": {
                                "type": "boolean",
                                "description": "Whether to send Enter after the keys",
                                "default": False
                            }
                        },
                        "required": ["pane_id", "keys"],
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="start_monitoring",
                    description="Start 1Hz background monitoring of all tmux panes",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="stop_monitoring", 
                    description="Stop background monitoring of tmux panes",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="system_snapshot",
                    description="Get complete system state including deployments, services, ports, and resources",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="check_deployments",
                    description="Scan .claude/agent_comms for deployment context and status",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="check_cloudflare",
                    description="Check status of Cloudflare tunnels",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="check_services",
                    description="Check systemd services and Docker containers",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="check_ports",
                    description="List all listening ports",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                ),
                Tool(
                    name="system_resources",
                    description="Get CPU, memory, disk usage and load",
                    inputSchema={
                        "type": "object",
                        "properties": {},
                        "additionalProperties": False
                    }
                )
            ]
        
        @self.server.call_tool()
        async def handle_call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
            """Handle tool calls."""
            logger.info(f"Calling tool: {name} with args: {arguments}")
            
            try:
                if name == "list_all_panes":
                    panes = await self.tmux_ops.list_all_panes()
                    return [TextContent(type="text", text=json.dumps(panes, indent=2))]
                    
                elif name == "capture_pane_content":
                    pane_id = arguments["pane_id"]
                    content = await self.tmux_ops.capture_pane_content(pane_id)
                    return [TextContent(type="text", text=content)]
                    
                elif name == "get_pane_history":
                    pane_id = arguments["pane_id"]
                    limit = arguments.get("limit", 10)
                    history = await self.tmux_ops.get_pane_history(pane_id, limit)
                    return [TextContent(type="text", text=json.dumps(history, indent=2))]
                    
                elif name == "send_escape":
                    pane_id = arguments["pane_id"]
                    result = await self.tmux_ops.send_escape(pane_id)
                    return [TextContent(type="text", text=result)]
                    
                elif name == "send_keys":
                    pane_id = arguments["pane_id"]
                    keys = arguments["keys"]
                    enter = arguments.get("enter", False)
                    result = await self.tmux_ops.send_keys(pane_id, keys, enter)
                    return [TextContent(type="text", text=result)]
                    
                elif name == "start_monitoring":
                    result = await self.start_monitoring()
                    return [TextContent(type="text", text=result)]
                    
                elif name == "stop_monitoring":
                    result = await self.stop_monitoring()
                    return [TextContent(type="text", text=result)]
                    
                elif name == "system_snapshot":
                    snapshot = await self.system_ops.full_system_snapshot()
                    return [TextContent(type="text", text=json.dumps(snapshot, indent=2))]
                    
                elif name == "check_deployments":
                    deployments = await self.system_ops.scan_deployments()
                    return [TextContent(type="text", text=json.dumps(deployments, indent=2))]
                    
                elif name == "check_cloudflare":
                    tunnels = await self.system_ops.check_cloudflare_tunnels()
                    return [TextContent(type="text", text=json.dumps(tunnels, indent=2))]
                    
                elif name == "check_services":
                    services = await self.system_ops.check_services()
                    return [TextContent(type="text", text=json.dumps(services, indent=2))]
                    
                elif name == "check_ports":
                    ports = await self.system_ops.check_ports()
                    return [TextContent(type="text", text=json.dumps(ports, indent=2))]
                    
                elif name == "system_resources":
                    resources = await self.system_ops.get_system_resources()
                    return [TextContent(type="text", text=json.dumps(resources, indent=2))]
                    
                else:
                    raise ValueError(f"Unknown tool: {name}")
                    
            except Exception as e:
                logger.error(f"Tool {name} failed: {e}", exc_info=True)
                return [TextContent(type="text", text=f"Error: {str(e)}")]
    
    async def start_monitoring(self) -> str:
        """Start background monitoring of tmux panes."""
        if self.monitoring_active:
            return "Monitoring is already active"
            
        self.monitoring_active = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("Started tmux monitoring at 1Hz")
        return "Started monitoring tmux panes at 1Hz"
    
    async def stop_monitoring(self) -> str:
        """Stop background monitoring."""
        if not self.monitoring_active:
            return "Monitoring is not active"
            
        self.monitoring_active = False
        if self.monitoring_task and not self.monitoring_task.done():
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
                
        logger.info("Stopped tmux monitoring")
        return "Stopped monitoring tmux panes"
    
    async def _monitoring_loop(self):
        """Background monitoring loop running at 1Hz."""
        while self.monitoring_active:
            try:
                # Monitor all panes
                await self.tmux_ops.monitor_all_panes()
                await asyncio.sleep(1.0)  # 1Hz
            except asyncio.CancelledError:
                logger.info("Monitoring loop cancelled")
                break
            except Exception as e:
                logger.error(f"Monitoring error: {e}", exc_info=True)
                await asyncio.sleep(1.0)  # Continue monitoring despite errors

async def main():
    """Main entry point using exact stdio pattern."""
    server_instance = TmuxMCPServer()
    
    # Use the exact stdio pattern
    async with stdio_server() as (read_stream, write_stream):
        await server_instance.server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="tmux-mcp",
                server_version="1.0.0",
                capabilities=server_instance.server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={}
                )
            )
        )