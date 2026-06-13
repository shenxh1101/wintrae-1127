import os
from datetime import datetime
from typing import List, Dict, Optional

from .models import MediaFile, ArchiveRule, KeywordFilter
from .utils import format_date, sanitize_filename, ensure_dir_exists


class RuleModule:
    def __init__(self):
        self.device_aliases = {
            "iphone": ["iphone", "apple"],
            "xiaomi": ["xiaomi", "mi"],
            "huawei": ["huawei", "honor"],
            "samsung": ["samsung", "galaxy"],
            "canon": ["canon"],
            "sony": ["sony"],
            "nikon": ["nikon"],
            "gopro": ["gopro"]
        }

    def group_files_by_date(self, files: List[MediaFile], date_format: str = "YYYY-MM-DD") -> Dict[str, List[MediaFile]]:
        groups = {}
        for media_file in files:
            date_str = format_date(media_file.created_time, date_format)
            if date_str not in groups:
                groups[date_str] = []
            groups[date_str].append(media_file)
        return groups

    def group_files_by_device(self, files: List[MediaFile]) -> Dict[str, List[MediaFile]]:
        groups = {}
        for media_file in files:
            device = media_file.device if media_file.device != "unknown" else "Unknown"
            if device not in groups:
                groups[device] = []
            groups[device].append(media_file)
        return groups

    def group_files_by_orientation(self, files: List[MediaFile]) -> Dict[str, List[MediaFile]]:
        groups = {"portrait": [], "landscape": [], "square": [], "unknown": []}
        for media_file in files:
            groups[media_file.orientation].append(media_file)
        return groups

    def generate_new_filename(self, media_file: MediaFile, project_name: str, index: int, 
                              pattern: str = "{project}_{date}_{device}_{index}") -> str:
        date_str = format_date(media_file.created_time, "YYYYMMDD")
        device = media_file.device if media_file.device != "unknown" else "unknown"
        
        new_name = pattern.format(
            project=project_name,
            date=date_str,
            device=device,
            index=f"{index:04d}",
            original_name=os.path.splitext(media_file.file_name)[0]
        )
        
        new_name = sanitize_filename(new_name)
        return f"{new_name}{media_file.extension}"

    def generate_target_path(self, media_file: MediaFile, rules: ArchiveRule) -> Optional[str]:
        if not rules.target_base_path:
            return None

        path_parts = []
        
        if rules.group_by_date:
            date_str = format_date(media_file.created_time, rules.date_format)
            path_parts.append(date_str)
        
        if rules.group_by_device:
            device = media_file.device if media_file.device != "unknown" else "Unknown"
            path_parts.append(device)

        target_dir = os.path.join(rules.target_base_path, *path_parts)
        
        if not ensure_dir_exists(target_dir):
            return None

        return target_dir

    def batch_rename_files(self, files: List[MediaFile], project_name: str, rules: ArchiveRule) -> None:
        grouped = self.group_files_by_date(files, rules.date_format)
        
        for date, date_files in grouped.items():
            if rules.group_by_device:
                device_groups = self.group_files_by_device(date_files)
                for device, device_files in device_groups.items():
                    self._rename_group(device_files, project_name, rules)
            else:
                self._rename_group(date_files, project_name, rules)

    def _rename_group(self, files: List[MediaFile], project_name: str, rules: ArchiveRule) -> None:
        files.sort(key=lambda x: x.created_time)
        
        for idx, media_file in enumerate(files, 1):
            new_name = self.generate_new_filename(media_file, project_name, idx, rules.project_name_pattern)
            target_dir = self.generate_target_path(media_file, rules)
            
            if target_dir:
                media_file.new_name = new_name
                media_file.target_path = os.path.join(target_dir, new_name)

    def filter_by_keywords(self, files: List[MediaFile], filter_obj: KeywordFilter) -> List[MediaFile]:
        if not filter_obj.keywords:
            return files

        filtered = []
        for media_file in files:
            filename = media_file.file_name
            if not filter_obj.case_sensitive:
                filename = filename.lower()
            
            matches = []
            for keyword in filter_obj.keywords:
                kw = keyword if filter_obj.case_sensitive else keyword.lower()
                matches.append(kw in filename)
            
            if filter_obj.match_all:
                if all(matches):
                    filtered.append(media_file)
            else:
                if any(matches):
                    filtered.append(media_file)
        
        return filtered

    def validate_rules(self, rules: ArchiveRule) -> List[str]:
        errors = []
        
        if not rules.target_base_path:
            errors.append("目标路径不能为空")
        
        if not os.path.isdir(rules.target_base_path):
            errors.append("目标路径不存在")
        
        if rules.backup_enabled and not rules.backup_path:
            errors.append("启用备份时，备份路径不能为空")
        
        if rules.backup_enabled and not os.path.isdir(rules.backup_path):
            errors.append("备份路径不存在")
        
        if not rules.project_name_pattern:
            errors.append("命名模板不能为空")
        
        return errors