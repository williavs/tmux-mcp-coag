#!/usr/bin/env python3
"""
Tmux MCP Server Entry Point
"""

import asyncio
import logging
import os
import sys
from pathlib import Path

# Add src directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from server import main

def setup_logging():
    """Setup logging to file with rotation."""
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)
    
    log_file = log_dir / "tmux-mcp.log"
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
        ]
    )
    
    # Suppress noisy logs
    logging.getLogger("asyncio").setLevel(logging.WARNING)

def run():
    """Run the MCP server."""
    setup_logging()
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("Starting Tmux MCP Server...")
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Server interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Server error: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    run()