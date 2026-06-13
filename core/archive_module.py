import os
import shutil
from datetime import datetime
from typing import List, Dict, Optional
import json
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill

from .models import MediaFile, ArchiveRule, ArchiveResult, RollbackEntry, ScanTask
from .utils import ensure_dir_exists, format_file_size, format_duration
from .duplicate_module import DuplicateModule
from .rule_module import RuleModule


class ArchiveModule:
    def __init__(self):
        self.duplicate_module = DuplicateModule()
        self.rule_module = RuleModule()
        self.rollback_history: List[RollbackEntry] = []

    def execute_archive(self, task: ScanTask) -> ArchiveResult:
        result = ArchiveResult(
            task_id=task.id,
            total_files=len(task.files),
            success_count=0,
            failed_count=0,
            duplicate_count=0,
            corrupted_count=0
        )

        if task.rules.duplicate_detection_enabled:
            duplicate_count = self.duplicate_module.mark_duplicates(
                task.files, 
                task.rules.duplicate_threshold
            )
            result.duplicate_count = duplicate_count

        self.rule_module.batch_rename_files(task.files, task.project_name, task.rules)

        rollback_operations = []

        for media_file in task.files:
            if media_file.is_duplicate:
                continue
            
            if media_file.is_corrupted:
                result.corrupted_count += 1
                continue

            try:
                if task.rules.backup_enabled:
                    backup_path = self._create_backup(media_file, task.rules)
                    if backup_path:
                        result.backed_up_files.append(backup_path)
                        rollback_operations.append({
                            'type': 'backup',
                            'source': media_file.file_path,
                            'backup': backup_path
                        })

                if media_file.target_path:
                    self._move_file(media_file)
                    result.moved_files.append(media_file.target_path)
                    result.success_count += 1
                    media_file.processed = True
                    
                    rollback_operations.append({
                        'type': 'move',
                        'source': media_file.file_path,
                        'target': media_file.target_path
                    })
            except Exception as e:
                result.failed_count += 1
                media_file.error_message = str(e)
                result.errors.append({
                    'file': media_file.file_path,
                    'error': str(e)
                })

        if rollback_operations:
            self.rollback_history.append(RollbackEntry(
                task_id=task.id,
                timestamp=datetime.now(),
                operations=rollback_operations
            ))

        task.status = "completed"
        task.completed_at = datetime.now()

        return result

    def _create_backup(self, media_file: MediaFile, rules: ArchiveRule) -> Optional[str]:
        if not rules.backup_path:
            return None

        backup_dir = os.path.join(rules.backup_path, "backup", datetime.now().strftime("%Y%m%d"))
        
        if not ensure_dir_exists(backup_dir):
            return None

        backup_path = os.path.join(backup_dir, media_file.file_name)
        shutil.copy2(media_file.file_path, backup_path)
        
        return backup_path

    def _move_file(self, media_file: MediaFile) -> None:
        if media_file.target_path and media_file.file_path != media_file.target_path:
            shutil.move(media_file.file_path, media_file.target_path)

    def rollback_last_operation(self) -> bool:
        if not self.rollback_history:
            return False

        last_entry = self.rollback_history[-1]
        
        success_count = 0
        total_count = 0
        
        for operation in reversed(last_entry.operations):
            try:
                if operation['type'] == 'move':
                    total_count += 1
                    if os.path.exists(operation['target']):
                        shutil.move(operation['target'], operation['source'])
                        success_count += 1
            except Exception:
                pass

        self.rollback_history.pop()
        return success_count == total_count or success_count > 0

    def generate_report(self, result: ArchiveResult, output_path: str) -> Optional[str]:
        try:
            report_dir = os.path.dirname(output_path)
            if report_dir and not os.path.exists(report_dir):
                os.makedirs(report_dir)

            with open(output_path, 'w', encoding='utf-8') as f:
                report = self._generate_report_content(result)
                f.write(report)

            result.report_path = output_path
            return output_path
        except Exception as e:
            print(f"Error generating report: {e}")
            return None

    def _generate_report_content(self, result: ArchiveResult) -> str:
        lines = []
        lines.append("=" * 60)
        lines.append("短视频素材归档报告")
        lines.append("=" * 60)
        lines.append(f"任务ID: {result.task_id}")
        lines.append(f"生成时间: {result.completed_at.strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("-" * 60)
        lines.append(f"总文件数: {result.total_files}")
        lines.append(f"成功归档: {result.success_count}")
        lines.append(f"失败数量: {result.failed_count}")
        lines.append(f"重复文件: {result.duplicate_count}")
        lines.append(f"损坏文件: {result.corrupted_count}")
        lines.append("-" * 60)
        
        if result.moved_files:
            lines.append("\n【已移动文件列表】")
            for idx, path in enumerate(result.moved_files, 1):
                lines.append(f"{idx}. {path}")
        
        if result.errors:
            lines.append("\n【错误列表】")
            for idx, error in enumerate(result.errors, 1):
                lines.append(f"{idx}. 文件: {error['file']}")
                lines.append(f"   错误: {error['error']}")
        
        lines.append("\n" + "=" * 60)
        return "\n".join(lines)

    def generate_excel_report(self, files: List[MediaFile], output_path: str) -> Optional[str]:
        try:
            workbook = openpyxl.Workbook()
            sheet = workbook.active
            sheet.title = "素材清单"

            headers = [
                "序号", "文件名", "原始路径", "新文件名", "目标路径",
                "大小", "时长", "分辨率", "方向", "设备",
                "创建时间", "是否重复", "是否损坏", "状态"
            ]

            header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
            header_font = Font(bold=True, color="FFFFFF")

            for col, header in enumerate(headers, 1):
                cell = sheet.cell(row=1, column=col, value=header)
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center")

            for row, media_file in enumerate(files, 2):
                sheet.cell(row=row, column=1, value=row - 1)
                sheet.cell(row=row, column=2, value=media_file.file_name)
                sheet.cell(row=row, column=3, value=media_file.file_path)
                sheet.cell(row=row, column=4, value=media_file.new_name or "")
                sheet.cell(row=row, column=5, value=media_file.target_path or "")
                sheet.cell(row=row, column=6, value=format_file_size(media_file.file_size))
                
                duration_str = format_duration(media_file.duration)
                sheet.cell(row=row, column=7, value=duration_str)
                
                if media_file.width and media_file.height:
                    resolution_str = f"{media_file.width}x{media_file.height}"
                else:
                    resolution_str = "未知"
                sheet.cell(row=row, column=8, value=resolution_str)
                
                sheet.cell(row=row, column=9, value=media_file.orientation if media_file.orientation != "unknown" else "未知")
                sheet.cell(row=row, column=10, value=media_file.device if media_file.device != "unknown" else "未知")
                sheet.cell(row=row, column=11, value=media_file.created_time.strftime("%Y-%m-%d %H:%M:%S"))
                sheet.cell(row=row, column=12, value="是" if media_file.is_duplicate else "否")
                sheet.cell(row=row, column=13, value="是" if media_file.is_corrupted else "否")
                sheet.cell(row=row, column=14, value="已处理" if media_file.processed else "待处理")

            for col in range(1, len(headers) + 1):
                sheet.column_dimensions[openpyxl.utils.get_column_letter(col)].width = 20

            workbook.save(output_path)
            return output_path
        except Exception as e:
            print(f"Error generating excel report: {e}")
            return None