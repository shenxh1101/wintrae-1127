import sys
import os
from datetime import datetime
from typing import List

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QTabWidget,
    QPushButton, QLineEdit, QLabel, QCheckBox, QComboBox,
    QFileDialog, QTableWidget, QTableWidgetItem, QProgressBar,
    QTextEdit, QGroupBox, QSpinBox, QSplitter, QMessageBox,
    QHeaderView, QAbstractItemView
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal

from core.models import MediaFile, ArchiveRule, ScanTask, KeywordFilter
from core.scan_module import ScanModule
from core.rule_module import RuleModule
from core.duplicate_module import DuplicateModule
from core.archive_module import ArchiveModule
from core.exception_module import ExceptionModule
from core.utils import format_file_size, format_duration


class ScanThread(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, source_path: str, extensions: List[str]):
        super().__init__()
        self.source_path = source_path
        self.extensions = extensions

    def run(self):
        try:
            scan_module = ScanModule()
            files = scan_module.scan_directory(self.source_path, self.extensions)
            self.finished.emit(files)
        except Exception as e:
            self.error.emit(str(e))


class ArchiveThread(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, task: ScanTask):
        super().__init__()
        self.task = task

    def run(self):
        try:
            archive_module = ArchiveModule()
            result = archive_module.execute_archive(self.task)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("短视频素材自动归档工具")
        self.setGeometry(100, 100, 1200, 800)

        self.scan_module = ScanModule()
        self.rule_module = RuleModule()
        self.duplicate_module = DuplicateModule()
        self.archive_module = ArchiveModule()
        self.exception_module = ExceptionModule()

        self.current_task: ScanTask = None
        self.last_archive_result = None
        self.all_files: List[MediaFile] = []
        self.filtered_files: List[MediaFile] = []

        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self.scan_tab = self.create_scan_tab()
        self.rule_tab = self.create_rule_tab()
        self.duplicate_tab = self.create_duplicate_tab()
        self.archive_tab = self.create_archive_tab()
        self.exception_tab = self.create_exception_tab()

        self.tabs.addTab(self.scan_tab, "扫描任务")
        self.tabs.addTab(self.rule_tab, "规则配置")
        self.tabs.addTab(self.duplicate_tab, "重复检测")
        self.tabs.addTab(self.archive_tab, "归档结果")
        self.tabs.addTab(self.exception_tab, "异常处理")

        self.status_bar = self.statusBar()
        self.status_bar.showMessage("就绪")

    def create_scan_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        source_group = QGroupBox("素材文件夹")
        source_layout = QHBoxLayout(source_group)
        self.source_path_edit = QLineEdit()
        self.source_path_edit.setPlaceholderText("选择要扫描的素材文件夹")
        browse_btn = QPushButton("浏览...")
        browse_btn.clicked.connect(self.browse_source_path)
        source_layout.addWidget(self.source_path_edit)
        source_layout.addWidget(browse_btn)

        project_group = QGroupBox("项目信息")
        project_layout = QHBoxLayout(project_group)
        project_layout.addWidget(QLabel("项目名称:"))
        self.project_name_edit = QLineEdit()
        self.project_name_edit.setPlaceholderText("输入项目名称")
        project_layout.addWidget(self.project_name_edit)

        scan_btn = QPushButton("开始扫描")
        scan_btn.clicked.connect(self.start_scan)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)

        self.file_table = QTableWidget()
        self.file_table.setColumnCount(8)
        self.file_table.setHorizontalHeaderLabels([
            "文件名", "大小", "时长", "分辨率", "方向", "设备", "创建时间", "状态"
        ])
        self.file_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.file_table.setEditTriggers(QAbstractItemView.NoEditTriggers)

        stats_group = QGroupBox("扫描统计")
        stats_layout = QHBoxLayout(stats_group)
        self.total_label = QLabel("总文件: 0")
        self.image_label = QLabel("图片: 0")
        self.video_label = QLabel("视频: 0")
        self.portrait_label = QLabel("竖屏: 0")
        self.landscape_label = QLabel("横屏: 0")
        stats_layout.addWidget(self.total_label)
        stats_layout.addWidget(self.image_label)
        stats_layout.addWidget(self.video_label)
        stats_layout.addWidget(self.portrait_label)
        stats_layout.addWidget(self.landscape_label)

        keyword_group = QGroupBox("关键词筛选")
        keyword_layout = QHBoxLayout(keyword_group)
        self.keyword_edit = QLineEdit()
        self.keyword_edit.setPlaceholderText("输入关键词，逗号分隔")
        self.match_all_check = QCheckBox("匹配全部")
        self.case_check = QCheckBox("大小写敏感")
        filter_btn = QPushButton("筛选")
        filter_btn.clicked.connect(self.filter_files)
        clear_btn = QPushButton("清除筛选")
        clear_btn.clicked.connect(self.clear_filter)
        keyword_layout.addWidget(self.keyword_edit)
        keyword_layout.addWidget(self.match_all_check)
        keyword_layout.addWidget(self.case_check)
        keyword_layout.addWidget(filter_btn)
        keyword_layout.addWidget(clear_btn)

        layout.addWidget(source_group)
        layout.addWidget(project_group)
        layout.addWidget(keyword_group)
        layout.addWidget(scan_btn)
        layout.addWidget(self.progress_bar)
        layout.addWidget(stats_group)
        layout.addWidget(self.file_table)

        return widget

    def create_rule_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        group_group = QGroupBox("分组设置")
        group_layout = QHBoxLayout(group_group)
        self.group_date_check = QCheckBox("按日期分组")
        self.group_date_check.setChecked(True)
        self.group_device_check = QCheckBox("按设备分组")
        self.group_device_check.setChecked(True)
        group_layout.addWidget(self.group_date_check)
        group_layout.addWidget(self.group_device_check)

        date_group = QGroupBox("日期格式")
        date_layout = QHBoxLayout(date_group)
        date_layout.addWidget(QLabel("格式:"))
        self.date_format_edit = QLineEdit("YYYY-MM-DD")
        date_layout.addWidget(self.date_format_edit)

        name_group = QGroupBox("命名规则")
        name_layout = QVBoxLayout(name_group)
        name_layout.addWidget(QLabel("命名模板 (支持变量: {project}, {date}, {device}, {index}, {original_name})"))
        self.name_pattern_edit = QLineEdit("{project}_{date}_{device}_{index}")
        name_layout.addWidget(self.name_pattern_edit)

        target_group = QGroupBox("目标路径")
        target_layout = QHBoxLayout(target_group)
        self.target_path_edit = QLineEdit()
        self.target_path_edit.setPlaceholderText("选择归档目标文件夹")
        target_browse_btn = QPushButton("浏览...")
        target_browse_btn.clicked.connect(self.browse_target_path)
        target_layout.addWidget(self.target_path_edit)
        target_layout.addWidget(target_browse_btn)

        backup_group = QGroupBox("备份设置")
        backup_layout = QHBoxLayout(backup_group)
        self.backup_check = QCheckBox("启用备份")
        self.backup_check.setChecked(True)
        self.backup_path_edit = QLineEdit()
        self.backup_path_edit.setPlaceholderText("选择备份文件夹")
        backup_browse_btn = QPushButton("浏览...")
        backup_browse_btn.clicked.connect(self.browse_backup_path)
        backup_layout.addWidget(self.backup_check)
        backup_layout.addWidget(self.backup_path_edit)
        backup_layout.addWidget(backup_browse_btn)

        duplicate_group = QGroupBox("重复检测")
        duplicate_layout = QHBoxLayout(duplicate_group)
        self.duplicate_check = QCheckBox("启用重复检测")
        self.duplicate_check.setChecked(True)
        duplicate_layout.addWidget(self.duplicate_check)
        duplicate_layout.addWidget(QLabel("相似度阈值:"))
        self.duplicate_threshold = QSpinBox()
        self.duplicate_threshold.setRange(0, 100)
        self.duplicate_threshold.setValue(95)
        duplicate_layout.addWidget(self.duplicate_threshold)
        duplicate_layout.addWidget(QLabel("%"))

        save_btn = QPushButton("保存规则")
        save_btn.clicked.connect(self.save_rules)

        layout.addWidget(group_group)
        layout.addWidget(date_group)
        layout.addWidget(name_group)
        layout.addWidget(target_group)
        layout.addWidget(backup_group)
        layout.addWidget(duplicate_group)
        layout.addWidget(save_btn)

        return widget

    def create_duplicate_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        detect_btn = QPushButton("检测重复文件")
        detect_btn.clicked.connect(self.detect_duplicates)

        self.duplicate_table = QTableWidget()
        self.duplicate_table.setColumnCount(4)
        self.duplicate_table.setHorizontalHeaderLabels([
            "重复文件", "大小", "重复源", "操作"
        ])
        self.duplicate_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.duplicate_stats = QLabel("重复文件: 0 个")

        layout.addWidget(detect_btn)
        layout.addWidget(self.duplicate_stats)
        layout.addWidget(self.duplicate_table)

        return widget

    def create_archive_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        preview_group = QGroupBox("归档预览")
        preview_layout = QVBoxLayout(preview_group)
        self.preview_table = QTableWidget()
        self.preview_table.setColumnCount(3)
        self.preview_table.setHorizontalHeaderLabels([
            "原始文件名", "新文件名", "目标路径"
        ])
        self.preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        preview_layout.addWidget(self.preview_table)

        action_group = QHBoxLayout()
        preview_btn = QPushButton("生成预览")
        preview_btn.clicked.connect(self.generate_preview)
        execute_btn = QPushButton("执行归档")
        execute_btn.clicked.connect(self.execute_archive)
        rollback_btn = QPushButton("回滚最近一次")
        rollback_btn.clicked.connect(self.rollback_archive)
        action_group.addWidget(preview_btn)
        action_group.addWidget(execute_btn)
        action_group.addWidget(rollback_btn)

        result_group = QGroupBox("归档结果")
        result_layout = QVBoxLayout(result_group)
        self.result_text = QTextEdit()
        self.result_text.setReadOnly(True)
        result_layout.addWidget(self.result_text)

        report_group = QHBoxLayout()
        report_btn = QPushButton("生成报告")
        report_btn.clicked.connect(self.generate_report)
        excel_btn = QPushButton("导出Excel清单")
        excel_btn.clicked.connect(self.export_excel)
        report_group.addWidget(report_btn)
        report_group.addWidget(excel_btn)

        layout.addWidget(preview_group)
        layout.addLayout(action_group)
        layout.addWidget(result_group)
        layout.addLayout(report_group)

        return widget

    def create_exception_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        detect_btn = QPushButton("检测损坏文件")
        detect_btn.clicked.connect(self.detect_corrupted)

        stats_group = QGroupBox("文件状态统计")
        stats_layout = QHBoxLayout(stats_group)
        self.stats_total = QLabel("总文件: 0")
        self.stats_healthy = QLabel("正常: 0")
        self.stats_corrupted = QLabel("损坏: 0")
        self.stats_duplicates = QLabel("重复: 0")
        stats_layout.addWidget(self.stats_total)
        stats_layout.addWidget(self.stats_healthy)
        stats_layout.addWidget(self.stats_corrupted)
        stats_layout.addWidget(self.stats_duplicates)

        self.exception_table = QTableWidget()
        self.exception_table.setColumnCount(3)
        self.exception_table.setHorizontalHeaderLabels([
            "文件名", "路径", "原因"
        ])
        self.exception_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        layout.addWidget(detect_btn)
        layout.addWidget(stats_group)
        layout.addWidget(self.exception_table)

        return widget

    def browse_source_path(self):
        path = QFileDialog.getExistingDirectory(self, "选择素材文件夹")
        if path:
            self.source_path_edit.setText(path)

    def browse_target_path(self):
        path = QFileDialog.getExistingDirectory(self, "选择目标文件夹")
        if path:
            self.target_path_edit.setText(path)

    def browse_backup_path(self):
        path = QFileDialog.getExistingDirectory(self, "选择备份文件夹")
        if path:
            self.backup_path_edit.setText(path)

    def start_scan(self):
        source_path = self.source_path_edit.text()
        if not source_path:
            QMessageBox.warning(self, "警告", "请选择素材文件夹")
            return

        if not os.path.isdir(source_path):
            QMessageBox.warning(self, "警告", "路径不存在")
            return

        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)

        self.scan_thread = ScanThread(source_path, [".mp4", ".mov", ".avi", ".mkv", ".jpg", ".jpeg", ".png", ".gif"])
        self.scan_thread.finished.connect(self.on_scan_finished)
        self.scan_thread.error.connect(self.on_scan_error)
        self.scan_thread.start()

    def on_scan_finished(self, files: List[MediaFile]):
        self.all_files = files
        self.filtered_files = files.copy()
        self.progress_bar.setVisible(False)
        self.update_file_table()
        self.update_scan_stats()
        self.status_bar.showMessage(f"扫描完成，共 {len(files)} 个文件")

    def on_scan_error(self, error: str):
        self.progress_bar.setVisible(False)
        QMessageBox.error(self, "错误", f"扫描失败: {error}")

    def update_file_table(self):
        self.file_table.setRowCount(0)
        for media_file in self.filtered_files:
            row = self.file_table.rowCount()
            self.file_table.insertRow(row)
            self.file_table.setItem(row, 0, QTableWidgetItem(media_file.file_name))
            self.file_table.setItem(row, 1, QTableWidgetItem(format_file_size(media_file.file_size)))
            
            duration_str = format_duration(media_file.duration)
            self.file_table.setItem(row, 2, QTableWidgetItem(duration_str))
            
            if media_file.width and media_file.height:
                resolution_str = f"{media_file.width}x{media_file.height}"
            else:
                resolution_str = "未知"
            self.file_table.setItem(row, 3, QTableWidgetItem(resolution_str))
            
            self.file_table.setItem(row, 4, QTableWidgetItem(media_file.orientation))
            self.file_table.setItem(row, 5, QTableWidgetItem(media_file.device if media_file.device != "unknown" else "未知"))
            self.file_table.setItem(row, 6, QTableWidgetItem(media_file.created_time.strftime("%Y-%m-%d %H:%M:%S")))
            
            status = "正常"
            if media_file.is_duplicate:
                status = "重复"
            if media_file.is_corrupted:
                status = "损坏"
            if media_file.processed:
                status = "已归档"
            self.file_table.setItem(row, 7, QTableWidgetItem(status))

    def update_scan_stats(self):
        total = len(self.filtered_files)
        images = sum(1 for f in self.filtered_files if f.extension.lower() in [".jpg", ".jpeg", ".png", ".gif"])
        videos = total - images
        portrait = sum(1 for f in self.filtered_files if f.orientation == "portrait")
        landscape = sum(1 for f in self.filtered_files if f.orientation == "landscape")

        self.total_label.setText(f"总文件: {total}")
        self.image_label.setText(f"图片: {images}")
        self.video_label.setText(f"视频: {videos}")
        self.portrait_label.setText(f"竖屏: {portrait}")
        self.landscape_label.setText(f"横屏: {landscape}")

    def filter_files(self):
        keywords = self.keyword_edit.text().strip()
        if not keywords:
            self.filtered_files = self.all_files.copy()
            self.update_file_table()
            self.update_scan_stats()
            return

        filter_obj = KeywordFilter(
            keywords=[kw.strip() for kw in keywords.split(",") if kw.strip()],
            match_all=self.match_all_check.isChecked(),
            case_sensitive=self.case_check.isChecked()
        )

        self.filtered_files = self.rule_module.filter_by_keywords(self.all_files, filter_obj)
        self.update_file_table()
        self.update_scan_stats()

    def clear_filter(self):
        self.keyword_edit.clear()
        self.filtered_files = self.all_files.copy()
        self.update_file_table()
        self.update_scan_stats()

    def save_rules(self):
        QMessageBox.information(self, "提示", "规则已保存")

    def get_current_rules(self) -> ArchiveRule:
        return ArchiveRule(
            group_by_date=self.group_date_check.isChecked(),
            group_by_device=self.group_device_check.isChecked(),
            date_format=self.date_format_edit.text(),
            project_name_pattern=self.name_pattern_edit.text(),
            target_base_path=self.target_path_edit.text(),
            backup_enabled=self.backup_check.isChecked(),
            backup_path=self.backup_path_edit.text(),
            duplicate_detection_enabled=self.duplicate_check.isChecked(),
            duplicate_threshold=self.duplicate_threshold.value()
        )

    def detect_duplicates(self):
        if not self.all_files:
            QMessageBox.warning(self, "警告", "请先扫描文件")
            return

        try:
            threshold = self.duplicate_threshold.value()
            self.duplicate_module.mark_duplicates(self.all_files, threshold)
            duplicates = [f for f in self.all_files if f.is_duplicate]

            self.duplicate_table.setRowCount(0)
            for media_file in duplicates:
                row = self.duplicate_table.rowCount()
                self.duplicate_table.insertRow(row)
                self.duplicate_table.setItem(row, 0, QTableWidgetItem(media_file.file_name))
                self.duplicate_table.setItem(row, 1, QTableWidgetItem(format_file_size(media_file.file_size)))
                duplicate_source = os.path.basename(media_file.duplicate_of) if media_file.duplicate_of else ""
                self.duplicate_table.setItem(row, 2, QTableWidgetItem(duplicate_source))

            self.duplicate_stats.setText(f"重复文件: {len(duplicates)} 个")
            self.status_bar.showMessage(f"检测完成，发现 {len(duplicates)} 个重复文件")
        except Exception as e:
            QMessageBox.error(self, "错误", f"检测重复文件失败: {str(e)}")

    def detect_corrupted(self):
        if not self.all_files:
            QMessageBox.warning(self, "警告", "请先扫描文件")
            return

        try:
            self.exception_module.detect_corrupted_files(self.all_files)
            corrupted = [f for f in self.all_files if f.is_corrupted]

            stats = self.exception_module.get_statistics(self.all_files)
            self.stats_total.setText(f"总文件: {stats['total']}")
            self.stats_healthy.setText(f"正常: {stats['healthy']}")
            self.stats_corrupted.setText(f"损坏: {stats['corrupted']}")
            self.stats_duplicates.setText(f"重复: {stats['duplicates']}")

            self.exception_table.setRowCount(0)
            for media_file in corrupted:
                reason = self.exception_module.get_corruption_reason(media_file)
                row = self.exception_table.rowCount()
                self.exception_table.insertRow(row)
                self.exception_table.setItem(row, 0, QTableWidgetItem(media_file.file_name))
                self.exception_table.setItem(row, 1, QTableWidgetItem(media_file.file_path))
                self.exception_table.setItem(row, 2, QTableWidgetItem(reason or "未知"))

            self.status_bar.showMessage(f"检测完成，发现 {len(corrupted)} 个损坏文件")
        except Exception as e:
            QMessageBox.error(self, "错误", f"检测损坏文件失败: {str(e)}")

    def generate_preview(self):
        if not self.all_files:
            QMessageBox.warning(self, "警告", "请先扫描文件")
            return

        project_name = self.project_name_edit.text() or "untitled"
        rules = self.get_current_rules()

        errors = self.rule_module.validate_rules(rules)
        if errors:
            QMessageBox.warning(self, "规则验证失败", "\n".join(errors))
            return

        try:
            self.rule_module.batch_rename_files(self.all_files, project_name, rules)

            self.preview_table.setRowCount(0)
            preview_count = 0
            for media_file in self.all_files:
                if not media_file.is_duplicate and not media_file.is_corrupted:
                    row = self.preview_table.rowCount()
                    self.preview_table.insertRow(row)
                    self.preview_table.setItem(row, 0, QTableWidgetItem(media_file.file_name))
                    self.preview_table.setItem(row, 1, QTableWidgetItem(media_file.new_name or ""))
                    self.preview_table.setItem(row, 2, QTableWidgetItem(media_file.target_path or ""))
                    preview_count += 1

            QMessageBox.information(self, "预览生成", f"预览已生成，共 {preview_count} 个文件待归档")
        except Exception as e:
            QMessageBox.error(self, "错误", f"生成预览失败: {str(e)}")

    def execute_archive(self):
        if not self.all_files:
            QMessageBox.warning(self, "警告", "请先扫描文件")
            return

        project_name = self.project_name_edit.text() or "untitled"
        rules = self.get_current_rules()

        errors = self.rule_module.validate_rules(rules)
        if errors:
            QMessageBox.warning(self, "规则验证失败", "\n".join(errors))
            return

        valid_files = [f for f in self.all_files if not f.is_duplicate and not f.is_corrupted]
        if not valid_files:
            QMessageBox.warning(self, "警告", "没有可归档的文件（所有文件都是重复或损坏的）")
            return

        reply = QMessageBox.question(
            self, "确认归档", 
            f"即将归档 {len(valid_files)} 个文件，是否继续？",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply != QMessageBox.Yes:
            return

        self.current_task = ScanTask(
            id="",
            source_path=self.source_path_edit.text(),
            project_name=project_name,
            rules=rules,
            files=self.all_files.copy()
        )

        self.archive_thread = ArchiveThread(self.current_task)
        self.archive_thread.finished.connect(self.on_archive_finished)
        self.archive_thread.error.connect(self.on_archive_error)
        self.archive_thread.start()
        self.status_bar.showMessage("正在执行归档...")

    def on_archive_finished(self, result):
        self.last_archive_result = result
        
        self.result_text.clear()
        self.result_text.append(f"任务ID: {result.task_id}")
        self.result_text.append(f"完成时间: {result.completed_at.strftime('%Y-%m-%d %H:%M:%S')}")
        self.result_text.append(f"总文件数: {result.total_files}")
        self.result_text.append(f"成功归档: {result.success_count}")
        self.result_text.append(f"失败数量: {result.failed_count}")
        self.result_text.append(f"重复文件: {result.duplicate_count}")
        self.result_text.append(f"损坏文件: {result.corrupted_count}")

        if result.moved_files:
            self.result_text.append("\n【已移动文件】")
            for path in result.moved_files:
                self.result_text.append(f"- {path}")

        if result.errors:
            self.result_text.append("\n【错误列表】")
            for error in result.errors:
                self.result_text.append(f"- {error['file']}: {error['error']}")

        self.status_bar.showMessage("归档完成")
        QMessageBox.information(self, "归档完成", f"成功归档 {result.success_count} 个文件")

    def on_archive_error(self, error: str):
        self.status_bar.showMessage("归档失败")
        QMessageBox.error(self, "归档失败", f"归档过程中发生错误: {error}")

    def rollback_archive(self):
        if not self.archive_module.rollback_history:
            QMessageBox.warning(self, "警告", "没有可回滚的操作记录")
            return

        reply = QMessageBox.question(
            self, "确认回滚", "确定要回滚最近一次归档操作吗？回滚后文件将恢复到原目录。",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        try:
            success = self.archive_module.rollback_last_operation()
            if success:
                for media_file in self.all_files:
                    if media_file.processed:
                        media_file.processed = False
                        media_file.target_path = None
                        media_file.new_name = None
                
                self.update_file_table()
                self.result_text.clear()
                self.result_text.append("已回滚最近一次归档操作")
                self.status_bar.showMessage("回滚完成")
                QMessageBox.information(self, "回滚成功", "已成功回滚最近一次归档操作，文件已恢复到原目录")
            else:
                QMessageBox.warning(self, "回滚失败", "回滚操作失败，请检查文件状态")
        except Exception as e:
            QMessageBox.error(self, "回滚失败", f"回滚过程中发生错误: {str(e)}")

    def generate_report(self):
        if not self.last_archive_result:
            QMessageBox.warning(self, "警告", "请先执行归档操作")
            return

        path, _ = QFileDialog.getSaveFileName(self, "保存报告", "", "文本文件 (*.txt)")
        if not path:
            return

        try:
            result_path = self.archive_module.generate_report(self.last_archive_result, path)
            if result_path:
                QMessageBox.information(self, "报告生成成功", f"报告已保存到:\n{result_path}")
                self.status_bar.showMessage("报告生成完成")
            else:
                QMessageBox.warning(self, "报告生成失败", "无法生成报告")
        except Exception as e:
            QMessageBox.error(self, "报告生成失败", f"生成报告时发生错误: {str(e)}")

    def export_excel(self):
        if not self.all_files:
            QMessageBox.warning(self, "警告", "请先扫描文件")
            return

        path, _ = QFileDialog.getSaveFileName(self, "导出Excel", "", "Excel文件 (*.xlsx)")
        if not path:
            return

        try:
            result_path = self.archive_module.generate_excel_report(self.all_files, path)
            if result_path:
                QMessageBox.information(self, "导出成功", f"Excel文件已保存到:\n{result_path}")
                self.status_bar.showMessage("Excel导出完成")
            else:
                QMessageBox.warning(self, "导出失败", "无法导出Excel文件")
        except Exception as e:
            QMessageBox.error(self, "导出失败", f"导出Excel时发生错误: {str(e)}")