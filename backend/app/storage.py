"""SQLite persistence for registered models, inspections and human reviews."""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from .config import DB_PATH, DEFAULT_ACTIVE_MODEL, INSPECTION_DIR

_INIT_LOCK = threading.Lock()
_INITIALIZED = False

SCHEMA = """
CREATE TABLE IF NOT EXISTS models (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    architecture TEXT,
    version TEXT,
    checkpoint_path TEXT,
    onnx_path TEXT,
    checkpoint_size_mb REAL,
    onnx_size_mb REAL,
    supported_industry TEXT,
    supported_classes TEXT,
    confidence_threshold REAL,
    metrics TEXT,
    validation TEXT,
    training TEXT,
    evaluation TEXT,
    registered_at TEXT,
    model_status TEXT,
    is_champion INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 0,
    sha256 TEXT,
    onnx_sha256 TEXT,
    imgsz INTEGER DEFAULT 256,
    params_m REAL,
    latency TEXT
);
CREATE TABLE IF NOT EXISTS inspections (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    source_type TEXT DEFAULT 'image',
    industry TEXT,
    product TEXT,
    production_batch TEXT,
    inspection_profile TEXT,
    original_filename TEXT,
    image_path TEXT,
    annotated_path TEXT,
    image_width INTEGER,
    image_height INTEGER,
    decision TEXT NOT NULL,
    severity TEXT,
    requires_human_confirmation INTEGER DEFAULT 1,
    reasons TEXT,
    defects TEXT,
    detections TEXT,
    model_id TEXT,
    model_name TEXT,
    model_version TEXT,
    confidence_threshold REAL,
    processing_ms REAL,
    inference_ms REAL,
    policy_version TEXT,
    frame_index INTEGER,
    video_path TEXT,
    video_summary TEXT,
    review_status TEXT DEFAULT 'PENDING',
    final_decision TEXT,
    reviewer TEXT,
    review_notes TEXT,
    reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_inspections_created ON inspections(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_inspections_decision ON inspections(decision);
CREATE INDEX IF NOT EXISTS idx_inspections_model ON inspections(model_id);
CREATE TABLE IF NOT EXISTS runtime_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
"""


def init_db() -> None:
    global _INITIALIZED
    if _INITIALIZED:
        return
    with _INIT_LOCK:
        if _INITIALIZED:
            return
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        INSPECTION_DIR.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(DB_PATH) as conn:
            conn.executescript(SCHEMA)
            existing = {row[1] for row in conn.execute("PRAGMA table_info(models)").fetchall()}
            for name, ddl in (
                ("onnx_sha256", "TEXT"), ("params_m", "REAL"), ("latency", "TEXT"),
            ):
                if name not in existing:
                    conn.execute(f"ALTER TABLE models ADD COLUMN {name} {ddl}")
            conn.execute("PRAGMA journal_mode=WAL")
            conn.commit()
        _INITIALIZED = True


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    init_db()
    connection = sqlite3.connect(DB_PATH, timeout=15, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return default


def _model_row(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "architecture": row["architecture"],
        "version": row["version"],
        "checkpoint_path": row["checkpoint_path"],
        "onnx_path": row["onnx_path"],
        "checkpoint_size_mb": row["checkpoint_size_mb"],
        "onnx_size_mb": row["onnx_size_mb"],
        "supported_industry": row["supported_industry"],
        "classes": _loads(row["supported_classes"], []),
        "confidence_threshold": row["confidence_threshold"],
        "metrics": _loads(row["metrics"], {}),
        "validation": _loads(row["validation"], {}),
        "training": _loads(row["training"], {}),
        "evaluation": _loads(row["evaluation"], {}),
        "registered_at": row["registered_at"],
        "status": row["model_status"],
        "is_champion": bool(row["is_champion"]),
        "is_active": bool(row["is_active"]),
        "sha256": row["sha256"],
        "onnx_sha256": row["onnx_sha256"],
        "imgsz": row["imgsz"],
        "params_m": row["params_m"],
        "latency": _loads(row["latency"], {}),
        "available": row["model_status"] == "available",
    }


def sync_models(models: list[dict]) -> None:
    """Upsert disk-discovered models while preserving the selected active one."""
    with connect() as conn:
        active_rows = conn.execute("SELECT id FROM models WHERE is_active = 1").fetchall()
        active_id = active_rows[0]["id"] if active_rows else None
        for model in models:
            conn.execute(
                """
                INSERT INTO models (id, name, architecture, version, checkpoint_path, onnx_path,
                    checkpoint_size_mb, onnx_size_mb, supported_industry, supported_classes,
                    confidence_threshold, metrics, validation, training, evaluation, registered_at,
                    model_status, is_champion, sha256, onnx_sha256, imgsz, params_m, latency)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name, architecture=excluded.architecture,
                    version=excluded.version, checkpoint_path=excluded.checkpoint_path,
                    onnx_path=excluded.onnx_path, checkpoint_size_mb=excluded.checkpoint_size_mb,
                    onnx_size_mb=excluded.onnx_size_mb, supported_industry=excluded.supported_industry,
                    supported_classes=excluded.supported_classes,
                    confidence_threshold=excluded.confidence_threshold, metrics=excluded.metrics,
                    validation=excluded.validation, training=excluded.training,
                    evaluation=excluded.evaluation, registered_at=excluded.registered_at,
                    model_status=excluded.model_status, is_champion=excluded.is_champion,
                    sha256=excluded.sha256, onnx_sha256=excluded.onnx_sha256,
                    imgsz=excluded.imgsz, params_m=excluded.params_m,
                    latency=CASE WHEN excluded.latency IN ('', '{}', 'null', NULL)
                                 THEN models.latency ELSE excluded.latency END
                """,
                (
                    model["id"], model["name"], model.get("architecture"), model.get("version"),
                    model.get("checkpoint_path"), model.get("onnx_path"),
                    model.get("checkpoint_size_mb"), model.get("onnx_size_mb"),
                    model.get("supported_industry"), json.dumps(model.get("classes", [])),
                    model.get("confidence_threshold"), json.dumps(model.get("metrics", {})),
                    json.dumps(model.get("validation", {})), json.dumps(model.get("training", {})),
                    json.dumps(model.get("evaluation", {})), model.get("registered_at"),
                    model.get("status", "unavailable"), int(model.get("is_champion", False)),
                    model.get("sha256"), model.get("onnx_sha256"), int(model.get("imgsz", 256)),
                    model.get("params_m"), json.dumps(model.get("latency", {})),
                ),
            )
        # Keep exactly one active model. Until an administrator explicitly
        # selects a model, the configured provisional champion is active.
        available = [row["id"] for row in conn.execute(
            "SELECT id FROM models WHERE model_status='available' ORDER BY id"
        ).fetchall()]
        selected = conn.execute(
            "SELECT value FROM runtime_settings WHERE key='active_model_user_selected'"
        ).fetchone()
        if not selected and DEFAULT_ACTIVE_MODEL in available:
            active_id = DEFAULT_ACTIVE_MODEL
        if active_id not in available:
            active_id = DEFAULT_ACTIVE_MODEL if DEFAULT_ACTIVE_MODEL in available else (
                available[0] if available else None
            )
        conn.execute("UPDATE models SET is_active = 0")
        if active_id:
            conn.execute("UPDATE models SET is_active = 1 WHERE id = ?", (active_id,))
            conn.execute(
                "INSERT INTO runtime_settings(key,value) VALUES('active_model',?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (active_id,)
            )


def list_models() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM models ORDER BY is_active DESC, is_champion DESC, name"
        ).fetchall()
    return [_model_row(row) for row in rows]


def get_model(model_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM models WHERE id = ?", (model_id,)).fetchone()
    return _model_row(row) if row else None


def update_model_latency(model_id: str, latency: dict) -> None:
    """Persist a measured benchmark result for a registered model."""
    with connect() as conn:
        conn.execute("UPDATE models SET latency = ? WHERE id = ?",
                     (json.dumps(latency), model_id))
        conn.commit()


def get_active_model() -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM models WHERE is_active = 1 LIMIT 1").fetchone()
    return _model_row(row) if row else None


def activate_model(model_id: str) -> dict | None:
    model = get_model(model_id)
    if not model or not model["available"]:
        return None
    with connect() as conn:
        conn.execute("UPDATE models SET is_active = 0")
        conn.execute("UPDATE models SET is_active = 1 WHERE id = ?", (model_id,))
        conn.execute(
            "INSERT INTO runtime_settings(key,value) VALUES('active_model',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (model_id,)
        )
        conn.execute(
            "INSERT INTO runtime_settings(key,value) VALUES('active_model_user_selected','1') "
            "ON CONFLICT(key) DO UPDATE SET value='1'"
        )
    return get_model(model_id)


def create_inspection(record: dict) -> dict:
    columns = [
        "id", "created_at", "source_type", "industry", "product", "production_batch",
        "inspection_profile", "original_filename", "image_path", "annotated_path",
        "image_width", "image_height", "decision", "severity", "requires_human_confirmation",
        "reasons", "defects", "detections", "model_id", "model_name", "model_version",
        "confidence_threshold", "processing_ms", "inference_ms", "policy_version",
        "frame_index", "video_path", "video_summary", "review_status",
    ]
    values = []
    for column in columns:
        value = record.get(column)
        if column in {"reasons", "defects", "detections", "video_summary"}:
            value = json.dumps(value or [] if column != "video_summary" else value or {})
        if column == "requires_human_confirmation":
            value = int(bool(value))
        values.append(value)
    with connect() as conn:
        conn.execute(
            f"INSERT OR REPLACE INTO inspections ({','.join(columns)}) "
            f"VALUES ({','.join('?' for _ in columns)})",
            values,
        )
    return get_inspection(record["id"])


def _inspection_row(row: sqlite3.Row) -> dict:
    result = dict(row)
    for key in ("reasons", "defects", "detections", "video_summary"):
        result[key] = _loads(result.get(key), [] if key != "video_summary" else {})
    result["requires_human_confirmation"] = bool(result.get("requires_human_confirmation"))
    return result


def get_inspection(inspection_id: str) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM inspections WHERE id = ?", (inspection_id,)).fetchone()
    return _inspection_row(row) if row else None


def list_inspections(filters: dict) -> tuple[list[dict], int]:
    clauses = []
    params: list[Any] = []
    for column in ("decision", "model_id", "product", "production_batch", "source_type"):
        value = filters.get(column)
        if value:
            clauses.append(f"i.{column} = ?")
            params.append(value)
    if filters.get("severity"):
        clauses.append("i.severity = ?")
        params.append(filters["severity"])
    if filters.get("review_status"):
        clauses.append("i.review_status = ?")
        params.append(filters["review_status"])
    if filters.get("date_from"):
        clauses.append("i.created_at >= ?")
        params.append(filters["date_from"])
    if filters.get("date_to"):
        clauses.append("i.created_at <= ?")
        params.append(filters["date_to"])
    if filters.get("defect_class"):
        clauses.append(
            "EXISTS (SELECT 1 FROM json_each(i.detections) "
            "WHERE json_extract(value, '$.class') = ?)"
        )
        params.append(filters["defect_class"])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    limit = max(1, min(int(filters.get("limit", 50)), 200))
    offset = max(0, int(filters.get("offset", 0)))
    with connect() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS n FROM inspections i {where}", params).fetchone()["n"]
        rows = conn.execute(
            f"SELECT * FROM inspections i {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
    return [_inspection_row(row) for row in rows], total


def review_inspection(inspection_id: str, decision: str, reviewer: str,
                      notes: str | None) -> dict | None:
    with connect() as conn:
        conn.execute(
            "UPDATE inspections SET review_status='COMPLETED', final_decision=?, reviewer=?, "
            "review_notes=?, reviewed_at=? WHERE id=?",
            (decision, reviewer, notes, datetime.now(timezone.utc).isoformat(), inspection_id),
        )
    return get_inspection(inspection_id)


def delete_inspection(inspection_id: str) -> bool:
    """Remove an inspection row (used by tests and QA resets). Media is left on disk."""
    with connect() as conn:
        cursor = conn.execute("DELETE FROM inspections WHERE id = ?", (inspection_id,))
    return cursor.rowcount > 0


def analytics_summary() -> dict:
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    day_ago = (now - timedelta(hours=24)).isoformat()
    week_ago = (now - timedelta(days=7)).isoformat()
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) n FROM inspections").fetchone()["n"]
        decisions = {row["decision"]: row["n"] for row in conn.execute(
            "SELECT decision, COUNT(*) n FROM inspections GROUP BY decision"
        ).fetchall()}
        last24 = conn.execute(
            "SELECT COUNT(*) n FROM inspections WHERE created_at >= ?", (day_ago,)
        ).fetchone()["n"]
        last7 = conn.execute(
            "SELECT COUNT(*) n FROM inspections WHERE created_at >= ?", (week_ago,)
        ).fetchone()["n"]
        pending = conn.execute(
            "SELECT COUNT(*) n FROM inspections WHERE review_status='PENDING'"
        ).fetchone()["n"]
        active = conn.execute(
            "SELECT model_id, COUNT(*) n, AVG(processing_ms) avg_ms FROM inspections "
            "WHERE created_at >= ? GROUP BY model_id ORDER BY n DESC", (week_ago,)
        ).fetchmany(10)
        confidence_rows = conn.execute(
            "SELECT json_extract(value, '$.confidence') c FROM inspections i, json_each(i.detections) "
            "WHERE i.created_at >= ?", (week_ago,)
        ).fetchall()
    confidences = [float(row["c"]) for row in confidence_rows if row["c"] is not None]
    return {
        "total_inspections": total,
        "pass_count": decisions.get("PASS", 0),
        "review_count": decisions.get("MANUAL_REVIEW", 0),
        "reject_count": decisions.get("REJECT", 0),
        "pending_reviews": pending,
        "inspections_last_24h": last24,
        "inspections_last_7d": last7,
        "inspection_rate_per_hour": round(last24 / 24, 2),
        "model_confidence": round(sum(confidences) / len(confidences), 4) if confidences else None,
        "detections_last_7d": len(confidences),
        "by_model": [dict(row) for row in active],
        "by_decision": [{"decision": "PASS", "n": decisions.get("PASS", 0)},
                        {"decision": "MANUAL_REVIEW", "n": decisions.get("MANUAL_REVIEW", 0)},
                        {"decision": "REJECT", "n": decisions.get("REJECT", 0)}],
        "generated_at": now.isoformat(),
    }


def analytics_defects() -> dict:
    with connect() as conn:
        class_rows = conn.execute(
            "SELECT json_extract(value,'$.class') class, COUNT(*) n, "
            "AVG(json_extract(value,'$.confidence')) avg_confidence "
            "FROM inspections i, json_each(i.detections) GROUP BY class ORDER BY n DESC"
        ).fetchall()
        decision_rows = conn.execute(
            "SELECT decision, COUNT(*) n FROM inspections GROUP BY decision ORDER BY n DESC"
        ).fetchall()
        severity_rows = conn.execute(
            "SELECT severity, COUNT(*) n FROM inspections GROUP BY severity"
        ).fetchall()
        timeline_rows = conn.execute(
            "SELECT substr(created_at,1,10) day, COUNT(*) n, "
            "SUM(CASE WHEN decision='REJECT' THEN 1 ELSE 0 END) rejects "
            "FROM inspections GROUP BY day ORDER BY day DESC LIMIT 30"
        ).fetchall()
        model_rows = conn.execute(
            "SELECT model_id, model_name, COUNT(*) n, "
            "SUM(CASE WHEN decision='REJECT' THEN 1 ELSE 0 END) rejects, "
            "AVG(processing_ms) avg_ms FROM inspections GROUP BY model_id ORDER BY n DESC"
        ).fetchall()
        recent = conn.execute(
            "SELECT id, created_at, decision, severity, model_name, detections, "
            "annotated_path, image_path FROM inspections ORDER BY created_at DESC LIMIT 8"
        ).fetchall()
    defects: list[dict] = []
    for row in recent:
        for detection in _loads(row["detections"], []):
            defects.append({
                "inspection_id": row["id"],
                "created_at": row["created_at"],
                "decision": row["decision"],
                "severity": row["severity"],
                "model_name": row["model_name"],
                "class": detection.get("class"),
                "confidence": detection.get("confidence"),
                "severity_detail": detection.get("severity"),
                "annotated_path": row["annotated_path"],
                "image_path": row["image_path"],
            })
    return {
        "by_class": [dict(row) for row in class_rows],
        "by_decision": [dict(row) for row in decision_rows],
        "by_severity": [dict(row) for row in severity_rows],
        "timeline": [dict(row) for row in reversed(timeline_rows)],
        "by_model": [dict(row) for row in model_rows],
        "recent_defects": defects[:24],
    }


def reset_for_tests() -> None:
    """Remove inspection rows only. Used by the API test suite."""
    with connect() as conn:
        conn.execute("DELETE FROM inspections")
