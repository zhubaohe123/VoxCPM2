"""
VoxCPM Platform - Database Layer
本地SQLite数据库，存储任务历史、音频元数据、用户配置
"""
import sqlite3
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from contextlib import contextmanager


DB_PATH = os.environ.get("VOXCPM_DB_PATH", str(Path(__file__).parent.parent.parent / "data" / "voxcpm.db"))


def _ensure_db_dir():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def get_db():
    """数据库连接上下文管理器"""
    _ensure_db_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """初始化数据库表结构"""
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                task_type TEXT NOT NULL DEFAULT 'tts',
                status TEXT NOT NULL DEFAULT 'pending',
                input_text TEXT,
                control_instruction TEXT,
                voice_preset TEXT,
                params_json TEXT,
                output_path TEXT,
                output_duration_ms INTEGER DEFAULT 0,
                error_message TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                completed_at TEXT
            );

            CREATE TABLE IF NOT EXISTS audio_files (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                filepath TEXT NOT NULL,
                file_size INTEGER DEFAULT 0,
                duration_ms INTEGER DEFAULT 0,
                sample_rate INTEGER DEFAULT 48000,
                format TEXT DEFAULT 'wav',
                task_id TEXT,
                tags TEXT DEFAULT '[]',
                voice_name TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id)
            );

            CREATE TABLE IF NOT EXISTS voice_presets (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                preset_type TEXT DEFAULT 'designed',
                reference_audio_path TEXT,
                params_json TEXT,
                is_favorite INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
            CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at);
            CREATE INDEX IF NOT EXISTS idx_audio_task ON audio_files(task_id);
            CREATE INDEX IF NOT EXISTS idx_audio_created ON audio_files(created_at);
        """)


# ============ Task CRUD ============

def create_task(
    task_type: str = "tts",
    input_text: str = "",
    control_instruction: str = "",
    voice_preset: str = "",
    params: dict = None,
) -> str:
    task_id = str(uuid.uuid4())[:12]
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO tasks (id, task_type, status, input_text, control_instruction,
               voice_preset, params_json, created_at, updated_at)
               VALUES (?, ?, 'pending', ?, ?, ?, ?, ?, ?)""",
            (task_id, task_type, input_text, control_instruction,
             voice_preset, json.dumps(params or {}, ensure_ascii=False), now, now),
        )
    return task_id


def update_task_status(task_id: str, status: str, output_path: str = None,
                       duration_ms: int = None, error: str = None):
    now = datetime.now().isoformat()
    with get_db() as conn:
        params = {"status": status, "updated_at": now}
        sets = ["status=:status", "updated_at=:updated_at"]
        if output_path:
            sets.append("output_path=:output_path")
            params["output_path"] = output_path
        if duration_ms is not None:
            sets.append("output_duration_ms=:duration_ms")
            params["duration_ms"] = duration_ms
        if error:
            sets.append("error_message=:error")
            params["error"] = error
        if status in ("completed", "failed"):
            sets.append("completed_at=:updated_at")
        conn.execute(
            f"UPDATE tasks SET {', '.join(sets)} WHERE id=:task_id",
            {**params, "task_id": task_id},
        )


def get_task(task_id: str) -> Optional[Dict]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None


def list_tasks(limit: int = 50, offset: int = 0, status: str = None) -> List[Dict]:
    with get_db() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status=? ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (status, limit, offset),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [dict(r) for r in rows]


def delete_task(task_id: str):
    with get_db() as conn:
        conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))


# ============ Audio Files CRUD ============

def save_audio_record(
    filename: str,
    filepath: str,
    file_size: int = 0,
    duration_ms: int = 0,
    sample_rate: int = 48000,
    fmt: str = "wav",
    task_id: str = None,
    tags: list = None,
    voice_name: str = None,
) -> str:
    audio_id = str(uuid.uuid4())[:12]
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO audio_files (id, filename, filepath, file_size, duration_ms,
               sample_rate, format, task_id, tags, voice_name, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (audio_id, filename, filepath, file_size, duration_ms,
             sample_rate, fmt, task_id, json.dumps(tags or [], ensure_ascii=False),
             voice_name, now),
        )
    return audio_id


def list_audio(limit: int = 50, offset: int = 0) -> List[Dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM audio_files ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        return [dict(r) for r in rows]


def get_audio(audio_id: str) -> Optional[Dict]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM audio_files WHERE id=?", (audio_id,)).fetchone()
        return dict(row) if row else None


def delete_audio(audio_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT filepath FROM audio_files WHERE id=?", (audio_id,)).fetchone()
        if row and os.path.exists(row["filepath"]):
            os.remove(row["filepath"])
        conn.execute("DELETE FROM audio_files WHERE id=?", (audio_id,))


def rename_audio(audio_id: str, new_name: str):
    with get_db() as conn:
        conn.execute("UPDATE audio_files SET filename=? WHERE id=?", (new_name, audio_id))


def tag_audio(audio_id: str, tags: list):
    with get_db() as conn:
        conn.execute(
            "UPDATE audio_files SET tags=? WHERE id=?",
            (json.dumps(tags, ensure_ascii=False), audio_id),
        )


# ============ Voice Presets CRUD ============

def save_voice_preset(
    name: str,
    description: str = "",
    preset_type: str = "designed",
    reference_audio_path: str = None,
    params: dict = None,
) -> str:
    preset_id = str(uuid.uuid4())[:12]
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO voice_presets (id, name, description, preset_type,
               reference_audio_path, params_json, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (preset_id, name, description, preset_type,
             reference_audio_path, json.dumps(params or {}, ensure_ascii=False), now, now),
        )
    return preset_id


def list_voice_presets() -> List[Dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM voice_presets ORDER BY is_favorite DESC, created_at DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_voice_preset(preset_id: str) -> Optional[Dict]:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM voice_presets WHERE id=?", (preset_id,)).fetchone()
        return dict(row) if row else None


def delete_voice_preset(preset_id: str):
    with get_db() as conn:
        conn.execute("DELETE FROM voice_presets WHERE id=?", (preset_id,))


def toggle_favorite_preset(preset_id: str):
    with get_db() as conn:
        conn.execute(
            "UPDATE voice_presets SET is_favorite = CASE WHEN is_favorite=0 THEN 1 ELSE 0 END WHERE id=?",
            (preset_id,),
        )


def update_voice_preset_audio(preset_id: str, reference_audio_path: str, params: dict = None):
    """更新音色预设的参考音频和参数"""
    now = datetime.now().isoformat()
    with get_db() as conn:
        if params is not None:
            conn.execute(
                "UPDATE voice_presets SET reference_audio_path=?, params_json=?, updated_at=? WHERE id=?",
                (reference_audio_path, json.dumps(params, ensure_ascii=False), now, preset_id),
            )
        else:
            conn.execute(
                "UPDATE voice_presets SET reference_audio_path=?, updated_at=? WHERE id=?",
                (reference_audio_path, now, preset_id),
            )


# ============ Settings ============

def get_setting(key: str, default: str = None) -> Optional[str]:
    with get_db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str):
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            "INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=?, updated_at=?",
            (key, value, now, value, now),
        )
