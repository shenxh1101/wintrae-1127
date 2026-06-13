import os
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any


@dataclass
class MediaFile:
    file_path: str
    file_name: str
    file_size: int
    extension: str
    created_time: datetime
    modified_time: datetime
    duration: Optional[float] = None
    width: Optional[int] = None
    height: Optional[int] = None
    orientation: str = "unknown"
    device: str = "unknown"
    camera_model: Optional[str] = None
    is_duplicate: bool = False
    duplicate_of: Optional[str] = None
    is_corrupted: bool = False
    hash_value: Optional[str] = None
    new_name: Optional[str] = None
    target_path: Optional[str] = None
    processed: bool = False
    error_message: Optional[str] = None


@dataclass
class ArchiveRule:
    group_by_date: bool = True
    group_by_device: bool = True
    date_format: str = "YYYY-MM-DD"
    project_name_pattern: str = "{project}_{date}_{device}_{index}"
    target_base_path: str = ""
    backup_enabled: bool = True
    backup_path: str = ""
    supported_extensions: List[str] = field(default_factory=lambda: [".mp4", ".mov", ".avi", ".mkv", ".jpg", ".png"])
    duplicate_detection_enabled: bool = True
    duplicate_threshold: int = 95


@dataclass
class ScanTask:
    id: str
    source_path: str
    project_name: str
    rules: ArchiveRule
    files: List[MediaFile] = field(default_factory=list)
    status: str = "pending"
    created_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None


@dataclass
class ArchiveResult:
    task_id: str
    total_files: int
    success_count: int
    failed_count: int
    duplicate_count: int
    corrupted_count: int
    moved_files: List[str] = field(default_factory=list)
    backed_up_files: List[str] = field(default_factory=list)
    errors: List[Dict[str, Any]] = field(default_factory=list)
    report_path: Optional[str] = None
    completed_at: datetime = field(default_factory=datetime.now)


@dataclass
class RollbackEntry:
    task_id: str
    timestamp: datetime
    operations: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class KeywordFilter:
    keywords: List[str] = field(default_factory=list)
    match_all: bool = False
    case_sensitive: bool = False