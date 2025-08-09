#!/usr/bin/env python3
"""
System Operations - Complete system awareness for AI agents
Provides fast snapshots of deployments, services, and system state
"""

import asyncio
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime
import os

class SystemOps:
    """System-wide monitoring and awareness operations"""
    
    def __init__(self):
        self.cache = {}
        self.cache_times = {}
        self.home = Path.home()
        self.agent_comms = self.home / ".claude" / "agent_comms"
        self.deployments_dir = self.home / ".claude" / "deployments"
    
    async def get_cached_or_fetch(self, key: str, fetcher, max_age: int = 60):
        """Cache results for fast repeated queries"""
        now = time.time()
        
        if key in self.cache:
            age = now - self.cache_times[key]
            if age < max_age:
                return self.cache[key]
        
        # Fetch fresh data
        data = await fetcher()
        self.cache[key] = data
        self.cache_times[key] = now
        return data
    
    async def run_command(self, cmd: str) -> str:
        """Run shell command asynchronously"""
        try:
            proc = await asyncio.create_subprocess_shell(
                cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await proc.communicate()
            return stdout.decode('utf-8')
        except Exception as e:
            return f"Error: {str(e)}"
    
    async def scan_deployments(self) -> Dict[str, Any]:
        """Scan .claude/agent_comms for deployment context"""
        deployments = {}
        
        if not self.agent_comms.exists():
            return {"error": "No agent_comms directory found"}
        
        for symlink in self.agent_comms.glob("*"):
            if symlink.is_symlink():
                target = symlink.resolve()
                
                # Detect deployment type and status
                deployment_info = {
                    "symlink": str(symlink),
                    "target": str(target),
                    "exists": target.exists(),
                    "type": "unknown",
                    "status": "unknown"
                }
                
                if target.exists():
                    # Check for deployment indicators
                    if (target / "docker-compose.yml").exists():
                        deployment_info["type"] = "docker-compose"
                        # Check if running
                        result = await self.run_command(f"cd {target} && docker-compose ps --quiet 2>/dev/null")
                        deployment_info["status"] = "running" if result.strip() else "stopped"
                    
                    elif (target / "Dockerfile").exists():
                        deployment_info["type"] = "docker"
                        # Check for running container with this path
                        result = await self.run_command(f"docker ps --filter label=com.docker.compose.project.working_dir={target} --quiet")
                        deployment_info["status"] = "running" if result.strip() else "stopped"
                    
                    elif (target / "package.json").exists():
                        deployment_info["type"] = "node"
                        # Check for node process
                        result = await self.run_command(f"lsof -i -P | grep node | grep {target.name}")
                        deployment_info["status"] = "running" if result else "stopped"
                    
                    elif (target / "requirements.txt").exists():
                        deployment_info["type"] = "python"
                        # Check for python process
                        result = await self.run_command(f"ps aux | grep python | grep {target.name}")
                        deployment_info["status"] = "running" if target.name in result else "stopped"
                    
                    # Get last modified time
                    deployment_info["last_modified"] = datetime.fromtimestamp(
                        target.stat().st_mtime
                    ).isoformat()
                
                deployments[symlink.name] = deployment_info
        
        return deployments
    
    async def check_cloudflare_tunnels(self) -> Dict[str, Any]:
        """Check status of cloudflared tunnels"""
        tunnels = {}
        
        # Check for cloudflared processes
        result = await self.run_command("ps aux | grep cloudflared | grep -v grep")
        
        if result:
            lines = result.strip().split('\n')
            for line in lines:
                # Extract tunnel info from process
                if "cloudflared" in line:
                    parts = line.split()
                    pid = parts[1]
                    
                    # Try to get more info about this tunnel
                    config_check = await self.run_command(f"lsof -p {pid} | grep .cloudflared")
                    
                    tunnel_info = {
                        "pid": pid,
                        "status": "running",
                        "command": ' '.join(parts[10:])[:100]  # First 100 chars of command
                    }
                    
                    # Try to extract URL from command
                    if "--url" in line:
                        idx = line.index("--url")
                        if idx != -1:
                            url_parts = line[idx:].split()
                            if len(url_parts) > 1:
                                tunnel_info["url"] = url_parts[1]
                    
                    tunnels[f"tunnel_{pid}"] = tunnel_info
        
        # Check cloudflared config directory
        cloudflared_dir = self.home / ".cloudflared"
        if cloudflared_dir.exists():
            config_files = list(cloudflared_dir.glob("*.yml"))
            tunnels["config_files"] = [str(f) for f in config_files]
        
        return tunnels
    
    async def check_services(self) -> Dict[str, Any]:
        """Check systemd services and docker containers"""
        services = {}
        
        # Check systemd services (user services)
        systemd_result = await self.run_command("systemctl --user list-units --state=running --no-pager --plain")
        if systemd_result:
            services["systemd_user"] = []
            for line in systemd_result.split('\n'):
                if ".service" in line:
                    parts = line.split()
                    if parts:
                        services["systemd_user"].append({
                            "name": parts[0],
                            "status": "running"
                        })
        
        # Check Docker containers
        docker_result = await self.run_command("docker ps --format '{{json .}}'")
        if docker_result and docker_result.strip():
            services["docker"] = []
            for line in docker_result.strip().split('\n'):
                try:
                    container = json.loads(line)
                    services["docker"].append({
                        "id": container.get("ID", "")[:12],
                        "name": container.get("Names", ""),
                        "image": container.get("Image", ""),
                        "ports": container.get("Ports", ""),
                        "status": container.get("Status", "")
                    })
                except json.JSONDecodeError:
                    continue
        
        return services
    
    async def check_ports(self) -> Dict[str, List[Dict[str, Any]]]:
        """Check listening ports"""
        ports = {"tcp": [], "udp": []}
        
        # Get listening TCP ports
        tcp_result = await self.run_command("ss -tlnp 2>/dev/null | grep LISTEN")
        if tcp_result:
            for line in tcp_result.split('\n'):
                if line and "LISTEN" in line:
                    parts = line.split()
                    if len(parts) >= 4:
                        addr_port = parts[3]
                        # Extract port number
                        if ':' in addr_port:
                            port = addr_port.split(':')[-1]
                            ports["tcp"].append({
                                "port": port,
                                "address": addr_port
                            })
        
        return ports
    
    async def get_system_resources(self) -> Dict[str, Any]:
        """Get system resource usage"""
        resources = {}
        
        # CPU usage
        cpu_result = await self.run_command("top -bn1 | grep 'Cpu(s)' | head -1")
        if cpu_result:
            # Parse CPU line
            cpu_parts = cpu_result.split(',')
            if cpu_parts:
                resources["cpu"] = cpu_parts[0].split(':')[-1].strip()
        
        # Memory usage
        mem_result = await self.run_command("free -h | grep Mem")
        if mem_result:
            parts = mem_result.split()
            if len(parts) >= 3:
                resources["memory"] = {
                    "total": parts[1],
                    "used": parts[2],
                    "available": parts[6] if len(parts) > 6 else parts[3]
                }
        
        # Disk usage
        disk_result = await self.run_command("df -h / | tail -1")
        if disk_result:
            parts = disk_result.split()
            if len(parts) >= 4:
                resources["disk"] = {
                    "total": parts[1],
                    "used": parts[2],
                    "available": parts[3],
                    "percent": parts[4]
                }
        
        # Load average
        load_result = await self.run_command("uptime")
        if "load average:" in load_result:
            load_part = load_result.split("load average:")[-1].strip()
            resources["load_average"] = load_part
        
        return resources
    
    async def full_system_snapshot(self) -> Dict[str, Any]:
        """Get complete system snapshot in one call"""
        # Run all checks in parallel for speed
        tasks = [
            self.get_cached_or_fetch("deployments", self.scan_deployments, max_age=30),
            self.get_cached_or_fetch("cloudflare", self.check_cloudflare_tunnels, max_age=30),
            self.get_cached_or_fetch("services", self.check_services, max_age=10),
            self.get_cached_or_fetch("ports", self.check_ports, max_age=10),
            self.get_cached_or_fetch("resources", self.get_system_resources, max_age=5)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "deployments": results[0] if not isinstance(results[0], Exception) else {"error": str(results[0])},
            "cloudflare_tunnels": results[1] if not isinstance(results[1], Exception) else {"error": str(results[1])},
            "services": results[2] if not isinstance(results[2], Exception) else {"error": str(results[2])},
            "ports": results[3] if not isinstance(results[3], Exception) else {"error": str(results[3])},
            "system_resources": results[4] if not isinstance(results[4], Exception) else {"error": str(results[4])}
        }
        
        return snapshot


# Test function
async def test_system_ops():
    """Test the system operations"""
    ops = SystemOps()
    
    print("🔍 Getting full system snapshot...")
    start = time.time()
    
    snapshot = await ops.full_system_snapshot()
    
    elapsed = time.time() - start
    print(f"✅ Snapshot completed in {elapsed:.2f} seconds")
    
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    asyncio.run(test_system_ops())