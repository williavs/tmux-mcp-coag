#!/usr/bin/env python3
"""
Tmux Operations - Handle all tmux interactions and SQLite storage
"""

import asyncio
import hashlib
import json
import logging
import sqlite3
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiosqlite

logger = logging.getLogger(__name__)

class TmuxOperations:
    """Handle tmux operations and content storage."""
    
    def __init__(self):
        self.db_path = Path(__file__).parent.parent / "logs" / "tmux_content.db" 
        self.db_path.parent.mkdir(exist_ok=True)
        asyncio.create_task(self._init_database())
    
    async def _init_database(self):
        """Initialize SQLite database for content history storage."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute("""
                    CREATE TABLE IF NOT EXISTS pane_content (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        pane_id TEXT NOT NULL,
                        content_hash TEXT NOT NULL,
                        content TEXT NOT NULL,
                        timestamp REAL NOT NULL,
                        session_name TEXT,
                        window_name TEXT,
                        UNIQUE(pane_id, content_hash)
                    )
                """)
                
                await db.execute("""
                    CREATE INDEX IF NOT EXISTS idx_pane_timestamp 
                    ON pane_content(pane_id, timestamp DESC)
                """)
                
                await db.execute("""
                    CREATE INDEX IF NOT EXISTS idx_content_hash 
                    ON pane_content(pane_id, content_hash)
                """)
                
                await db.commit()
                logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Database initialization failed: {e}", exc_info=True)
    
    async def _run_tmux_command(self, args: List[str]) -> str:
        """Run tmux command and return output."""
        try:
            cmd = ["tmux"] + args
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode != 0:
                error_msg = stderr.decode('utf-8', errors='replace').strip()
                raise subprocess.CalledProcessError(process.returncode, cmd, error_msg)
                
            return stdout.decode('utf-8', errors='replace').strip()
            
        except subprocess.CalledProcessError as e:
            logger.error(f"Tmux command failed: {' '.join(args)}, error: {e}")
            raise
        except Exception as e:
            logger.error(f"Failed to run tmux command: {e}", exc_info=True)
            raise
    
    async def list_sessions(self) -> List[Dict[str, Any]]:
        """List all tmux sessions."""
        try:
            output = await self._run_tmux_command([
                "list-sessions", "-F", 
                "#{session_name}|#{session_windows}|#{session_created}|#{session_attached}"
            ])
            
            sessions = []
            for line in output.split('\n'):
                if line.strip():
                    parts = line.split('|')
                    if len(parts) >= 4:
                        sessions.append({
                            'session_name': parts[0],
                            'windows': int(parts[1]) if parts[1].isdigit() else 0,
                            'created': parts[2],
                            'attached': parts[3] == '1'
                        })
            
            return sessions
            
        except subprocess.CalledProcessError:
            # No sessions running
            return []
        except Exception as e:
            logger.error(f"Failed to list sessions: {e}", exc_info=True)
            return []
    
    async def list_all_panes(self) -> List[Dict[str, Any]]:
        """List all tmux panes across all sessions."""
        try:
            output = await self._run_tmux_command([
                "list-panes", "-a", "-F",
                "#{session_name}|#{window_name}|#{pane_id}|#{pane_index}|#{pane_width}|#{pane_height}|#{pane_current_command}|#{pane_title}"
            ])
            
            panes = []
            for line in output.split('\n'):
                if line.strip():
                    parts = line.split('|')
                    if len(parts) >= 8:
                        panes.append({
                            'session_name': parts[0],
                            'window_name': parts[1],
                            'pane_id': parts[2],
                            'pane_index': int(parts[3]) if parts[3].isdigit() else 0,
                            'width': int(parts[4]) if parts[4].isdigit() else 0,
                            'height': int(parts[5]) if parts[5].isdigit() else 0,
                            'command': parts[6],
                            'title': parts[7]
                        })
            
            return panes
            
        except subprocess.CalledProcessError:
            # No panes/sessions running
            return []
        except Exception as e:
            logger.error(f"Failed to list panes: {e}", exc_info=True)
            return []
    
    async def capture_pane_content(self, pane_id: str) -> str:
        """Capture current content of a specific pane."""
        try:
            # Capture with line wrapping and escape sequences
            content = await self._run_tmux_command([
                "capture-pane", "-t", pane_id, "-p"
            ])
            
            return content
            
        except Exception as e:
            logger.error(f"Failed to capture pane {pane_id}: {e}", exc_info=True)
            return f"Error capturing pane {pane_id}: {str(e)}"
    
    async def send_keys(self, pane_id: str, keys: str, enter: bool = False) -> str:
        """Send keys to a specific pane."""
        try:
            cmd_args = ["send-keys", "-t", pane_id, keys]
            if enter:
                cmd_args.append("C-m")  # Enter key
                
            await self._run_tmux_command(cmd_args)
            action = f"Sent keys '{keys}'" + (" + Enter" if enter else "")
            logger.info(f"{action} to pane {pane_id}")
            return f"Successfully {action.lower()} to pane {pane_id}"
            
        except Exception as e:
            logger.error(f"Failed to send keys to pane {pane_id}: {e}", exc_info=True)
            return f"Error sending keys to pane {pane_id}: {str(e)}"
    
    async def send_escape(self, pane_id: str) -> str:
        """Send escape key to a specific pane."""
        try:
            await self._run_tmux_command([
                "send-keys", "-t", pane_id, "Escape"
            ])
            
            logger.info(f"Sent Escape to pane {pane_id}")
            return f"Successfully sent Escape to pane {pane_id}"
            
        except Exception as e:
            logger.error(f"Failed to send escape to pane {pane_id}: {e}", exc_info=True)
            return f"Error sending escape to pane {pane_id}: {str(e)}"
    
    async def _store_pane_content(self, pane_id: str, content: str, session_name: str = "", window_name: str = ""):
        """Store pane content in database with deduplication."""
        if not content.strip():
            return  # Skip empty content
            
        # Create content hash for deduplication
        content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()
        timestamp = time.time()
        
        try:
            async with aiosqlite.connect(self.db_path) as db:
                # Try to insert, ignore if duplicate (pane_id + content_hash already exists)
                await db.execute("""
                    INSERT OR IGNORE INTO pane_content 
                    (pane_id, content_hash, content, timestamp, session_name, window_name)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (pane_id, content_hash, content, timestamp, session_name, window_name))
                
                await db.commit()
                
        except Exception as e:
            logger.error(f"Failed to store content for pane {pane_id}: {e}", exc_info=True)
    
    async def get_pane_history(self, pane_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get historical content for a pane from SQLite storage."""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                cursor = await db.execute("""
                    SELECT content, timestamp, session_name, window_name
                    FROM pane_content 
                    WHERE pane_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                """, (pane_id, limit))
                
                rows = await cursor.fetchall()
                
                history = []
                for row in rows:
                    history.append({
                        'content': row[0],
                        'timestamp': row[1],
                        'datetime': datetime.fromtimestamp(row[1]).isoformat(),
                        'session_name': row[2],
                        'window_name': row[3]
                    })
                
                return history
                
        except Exception as e:
            logger.error(f"Failed to get history for pane {pane_id}: {e}", exc_info=True)
            return []
    
    async def monitor_all_panes(self):
        """Monitor all panes and store content changes."""
        try:
            panes = await self.list_all_panes()
            
            for pane in panes:
                pane_id = pane.get('pane_id', '')
                session_name = pane.get('session_name', '')
                window_name = pane.get('window_name', '')
                
                if pane_id:
                    content = await self.capture_pane_content(pane_id)
                    await self._store_pane_content(pane_id, content, session_name, window_name)
                    
        except Exception as e:
            logger.error(f"Failed to monitor panes: {e}", exc_info=True)