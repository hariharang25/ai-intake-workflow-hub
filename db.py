import sqlite3
import json
import os
from datetime import datetime

DB_PATH = "workflows.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Create requests table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        original_text TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    
    # Create interpretations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS interpretations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        summary TEXT NOT NULL,
        priority TEXT NOT NULL,
        deadline TEXT,
        missing_information TEXT,
        automation_potential TEXT,
        human_confirmation_needed TEXT,
        FOREIGN KEY (request_id) REFERENCES requests (id) ON DELETE CASCADE
    )
    """)
    
    # Create action_items table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS action_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        routing TEXT NOT NULL,
        reason TEXT NOT NULL,
        status TEXT NOT NULL,
        tool_name TEXT,
        tool_args TEXT,
        tool_output TEXT,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (request_id) REFERENCES requests (id) ON DELETE CASCADE
    )
    """)
    
    # Create activity_logs table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS activity_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER,
        message TEXT NOT NULL,
        level TEXT NOT NULL,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (request_id) REFERENCES requests (id) ON DELETE CASCADE
    )
    """)
    
    conn.commit()
    conn.close()

def add_request(original_text: str) -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO requests (original_text, status) VALUES (?, ?)",
        (original_text, "pending")
    )
    request_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return request_id

def update_request_status(request_id: int, status: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE requests SET status = ? WHERE id = ?",
        (status, request_id)
    )
    conn.commit()
    conn.close()

def add_interpretation(request_id: int, title: str, summary: str, priority: str, 
                       deadline: str, missing_info: str, auto_potential: str, human_confirm: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO interpretations 
        (request_id, title, summary, priority, deadline, missing_information, automation_potential, human_confirmation_needed)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (request_id, title, summary, priority, deadline, missing_info, auto_potential, human_confirm)
    )
    conn.commit()
    conn.close()

def add_action_item(request_id: int, title: str, routing: str, reason: str, 
                    tool_name: str, tool_args: dict, status: str = "pending") -> int:
    conn = get_db_connection()
    cursor = conn.cursor()
    args_str = json.dumps(tool_args) if tool_args else None
    cursor.execute(
        """INSERT INTO action_items 
        (request_id, title, routing, reason, status, tool_name, tool_args, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
        (request_id, title, routing, reason, status, tool_name, args_str)
    )
    action_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return action_id

def update_action_item_status(action_id: int, status: str, tool_output: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if tool_output is not None:
        cursor.execute(
            """UPDATE action_items 
            SET status = ?, tool_output = ?, updated_at = CURRENT_TIMESTAMP 
            WHERE id = ?""",
            (status, tool_output, action_id)
        )
    else:
        cursor.execute(
            """UPDATE action_items 
            SET status = ?, updated_at = CURRENT_TIMESTAMP 
            WHERE id = ?""",
            (status, action_id)
        )
    conn.commit()
    conn.close()

def update_action_item_args(action_id: int, tool_args: dict):
    conn = get_db_connection()
    cursor = conn.cursor()
    args_str = json.dumps(tool_args)
    cursor.execute(
        """UPDATE action_items 
        SET tool_args = ?, updated_at = CURRENT_TIMESTAMP 
        WHERE id = ?""",
        (args_str, action_id)
    )
    conn.commit()
    conn.close()

def add_log(request_id: int, message: str, level: str = "info"):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO activity_logs (request_id, message, level) VALUES (?, ?, ?)",
        (request_id, message, level)
    )
    conn.commit()
    conn.close()

def get_action_item(action_id: int) -> dict:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM action_items WHERE id = ?", (action_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        res = dict(row)
        res["tool_args"] = json.loads(res["tool_args"]) if res["tool_args"] else {}
        return res
    return None

def get_workflow(request_id: int) -> dict:
    conn = get_db_connection()
    
    # Get request
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM requests WHERE id = ?", (request_id,))
    req = cursor.fetchone()
    if not req:
        conn.close()
        return None
    
    # Get interpretation
    cursor.execute("SELECT * FROM interpretations WHERE request_id = ?", (request_id,))
    interpretation = cursor.fetchone()
    
    # Get action items
    cursor.execute("SELECT * FROM action_items WHERE request_id = ? ORDER BY id ASC", (request_id,))
    actions = cursor.fetchall()
    
    # Get logs
    cursor.execute("SELECT * FROM activity_logs WHERE request_id = ? ORDER BY timestamp ASC", (request_id,))
    logs = cursor.fetchall()
    
    conn.close()
    
    formatted_actions = []
    for act in actions:
        act_dict = dict(act)
        act_dict["tool_args"] = json.loads(act_dict["tool_args"]) if act_dict["tool_args"] else {}
        formatted_actions.append(act_dict)
        
    return {
        "request": dict(req),
        "interpretation": dict(interpretation) if interpretation else None,
        "actions": formatted_actions,
        "logs": [dict(l) for l in logs]
    }

def get_all_workflows() -> list:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT r.id, r.original_text, r.status, r.created_at, i.title, i.priority, i.deadline
        FROM requests r
        LEFT JOIN interpretations i ON r.id = i.request_id
        ORDER BY r.created_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    
    workflows = []
    for r in rows:
        workflows.append({
            "id": r["id"],
            "original_text": r["original_text"],
            "status": r["status"],
            "created_at": r["created_at"],
            "title": r["title"] or "Processing...",
            "priority": r["priority"] or "N/A",
            "deadline": r["deadline"] or "N/A"
        })
    return workflows

def get_logs(request_id: int = None) -> list:
    conn = get_db_connection()
    cursor = conn.cursor()
    if request_id:
        cursor.execute("SELECT * FROM activity_logs WHERE request_id = ? ORDER BY timestamp DESC", (request_id,))
    else:
        cursor.execute("SELECT * FROM activity_logs ORDER BY timestamp DESC LIMIT 100")
    rows = cursor.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# Auto-initialize database on import
init_db()
