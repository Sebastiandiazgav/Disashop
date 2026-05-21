"""
DisaAgent - SQLite Database
Persistent storage for transactions, sessions, and analytics.
"""

import sqlite3
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Optional
import threading

DB_PATH = Path(__file__).parent.parent / "disaagent.db"


def get_connection() -> sqlite3.Connection:
    """Get a SQLite connection with row factory."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize database tables."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            tool_name TEXT NOT NULL,
            description TEXT,
            commission REAL DEFAULT 0,
            amount REAL DEFAULT 0,
            agent TEXT,
            session_id TEXT,
            metadata TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS agent_calls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            agent TEXT NOT NULL,
            intent TEXT,
            tools_used TEXT,
            confidence REAL,
            response_time_ms INTEGER,
            tokens_estimated INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS guardrail_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            stage TEXT,
            action TEXT,
            message_preview TEXT,
            session_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(type);
        CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(created_at);
        CREATE INDEX IF NOT EXISTS idx_agent_calls_agent ON agent_calls(agent);
        CREATE INDEX IF NOT EXISTS idx_agent_calls_date ON agent_calls(created_at);
    """)

    conn.commit()
    conn.close()


# ============================================
# Transaction Operations
# ============================================

def save_transaction(
    type: str,
    tool_name: str,
    description: str = "",
    commission: float = 0,
    amount: float = 0,
    agent: str = "",
    session_id: str = "",
    metadata: dict = None,
):
    """Save a transaction to the database."""
    conn = get_connection()
    conn.execute(
        """INSERT INTO transactions (type, tool_name, description, commission, amount, agent, session_id, metadata)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (type, tool_name, description, commission, amount, agent, session_id,
         json.dumps(metadata or {}, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()


def get_transactions(limit: int = 50, days: int = 7) -> List[Dict]:
    """Get recent transactions."""
    conn = get_connection()
    since = (datetime.now() - timedelta(days=days)).isoformat()
    rows = conn.execute(
        "SELECT * FROM transactions WHERE created_at >= ? ORDER BY created_at DESC LIMIT ?",
        (since, limit),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================
# Agent Call Operations
# ============================================

def save_agent_call(
    session_id: str,
    agent: str,
    intent: str = "",
    tools_used: list = None,
    confidence: float = 0,
    response_time_ms: int = 0,
):
    """Save an agent call for analytics."""
    conn = get_connection()
    conn.execute(
        """INSERT INTO agent_calls (session_id, agent, intent, tools_used, confidence, response_time_ms)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (session_id, agent, intent, json.dumps(tools_used or []), confidence, response_time_ms),
    )
    conn.commit()
    conn.close()


def save_guardrail_event(event_type: str, stage: str, action: str, message_preview: str = "", session_id: str = ""):
    """Save a guardrail event."""
    conn = get_connection()
    conn.execute(
        """INSERT INTO guardrail_events (event_type, stage, action, message_preview, session_id)
           VALUES (?, ?, ?, ?, ?)""",
        (event_type, stage, action, message_preview[:100], session_id),
    )
    conn.commit()
    conn.close()


# ============================================
# Analytics Queries
# ============================================

def get_analytics_summary(days: int = 7) -> Dict:
    """Get analytics summary for dashboard."""
    conn = get_connection()
    since = (datetime.now() - timedelta(days=days)).isoformat()

    # Total transactions and commission
    row = conn.execute(
        "SELECT COUNT(*) as total, COALESCE(SUM(commission), 0) as total_commission FROM transactions WHERE created_at >= ?",
        (since,),
    ).fetchone()
    total_transactions = row["total"]
    total_commission = row["total_commission"]

    # Transactions by type
    by_type = conn.execute(
        "SELECT type, COUNT(*) as count, COALESCE(SUM(commission), 0) as commission FROM transactions WHERE created_at >= ? GROUP BY type",
        (since,),
    ).fetchall()

    # Agent usage
    agent_usage = conn.execute(
        "SELECT agent, COUNT(*) as calls FROM agent_calls WHERE created_at >= ? GROUP BY agent",
        (since,),
    ).fetchall()

    # Guardrail blocks
    blocks = conn.execute(
        "SELECT COUNT(*) as total FROM guardrail_events WHERE action = 'blocked' AND created_at >= ?",
        (since,),
    ).fetchone()

    # Daily commission trend
    daily_trend = conn.execute(
        """SELECT DATE(created_at) as day, COALESCE(SUM(commission), 0) as commission, COUNT(*) as transactions
           FROM transactions WHERE created_at >= ? GROUP BY DATE(created_at) ORDER BY day""",
        (since,),
    ).fetchall()

    # Top tools
    top_tools = conn.execute(
        "SELECT tool_name, COUNT(*) as uses FROM transactions WHERE created_at >= ? GROUP BY tool_name ORDER BY uses DESC LIMIT 5",
        (since,),
    ).fetchall()

    conn.close()

    return {
        "period_days": days,
        "total_transactions": total_transactions,
        "total_commission": round(total_commission, 2),
        "by_type": [dict(r) for r in by_type],
        "agent_usage": [dict(r) for r in agent_usage],
        "guardrail_blocks": blocks["total"],
        "daily_trend": [dict(r) for r in daily_trend],
        "top_tools": [dict(r) for r in top_tools],
    }


# Initialize on import
init_database()
