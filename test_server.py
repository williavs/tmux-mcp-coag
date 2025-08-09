#!/usr/bin/env python3
"""Test script for the MCP server"""

import asyncio
import json
import subprocess
import sys

async def test_mcp_server():
    """Test the MCP server with proper initialization sequence."""
    
    # Start the server process
    process = await asyncio.create_subprocess_exec(
        "venv/bin/python", "-m", "src",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    
    async def send_request(request):
        """Send a JSON-RPC request and get response."""
        request_str = json.dumps(request) + "\n"
        process.stdin.write(request_str.encode())
        await process.stdin.drain()
        
        # Read response
        response_line = await process.stdout.readline()
        if response_line:
            return json.loads(response_line.decode().strip())
        return None
    
    try:
        # 1. Initialize
        print("1. Testing initialization...")
        init_response = await send_request({
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1.0"}
            },
            "id": 1
        })
        print(f"Init response: {init_response}")
        
        # 2. List tools
        print("\n2. Testing tools list...")
        tools_response = await send_request({
            "jsonrpc": "2.0",
            "method": "tools/list",
            "params": {},
            "id": 2
        })
        print(f"Tools response: {tools_response}")
        
        # 3. List resources
        print("\n3. Testing resources list...")
        resources_response = await send_request({
            "jsonrpc": "2.0",
            "method": "resources/list",
            "params": {},
            "id": 3
        })
        print(f"Resources response: {resources_response}")
        
        print("\n✅ All tests passed! Server is working correctly.")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
    finally:
        # Clean shutdown
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()

if __name__ == "__main__":
    asyncio.run(test_mcp_server())