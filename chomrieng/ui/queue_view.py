from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import DownloadStatus, DownloadTask, format_file_size, parse_speed_limit_bytes
from ..strings import AppStrings
from .widgets import ArtworkLabel, ImageCache, SpeedGraphWidget


class QueueView(QWidget):
    cancel_clicked = Signal(str)
    pause_clicked = Signal(str)
    resume_clicked = Signal(str)
    refresh_link_clicked = Signal(str)
    retry_clicked = Signal(str)
    retry_all_clicked = Signal()
    remove_clicked = Signal(str)
    copy_log_clicked = Signal(str)
    clear_completed_clicked = Signal()
    concurrency_changed = Signal(int)

    def __init__(self, image_cache: ImageCache, strings: AppStrings, concurrency: int = 3) -> None:
        super().__init__()
        self._cache = image_cache
        self._strings = strings
        self._tasks: list[DownloadTask] = []
        self._concurrency = max(1, min(5, int(concurrency)))
        self._building = True

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        header.addWidget(self.page_title)
        self.active_badge = QLabel()
        self.active_badge.setObjectName("Badge")
        self.active_badge.setVisible(False)
        header.addSpacing(8)
        header.addWidget(self.active_badge)
        header.addStretch(1)

        self.conc_lbl = QLabel()
        self.conc_lbl.setObjectName("MutedText")
        header.addWidget(self.conc_lbl)
        self.conc_combo = QComboBox()
        for n in range(1, 6):
            self.conc_combo.addItem("", n)
        self.conc_combo.setCurrentIndex(self._concurrency - 1)
        self.conc_combo.currentIndexChanged.connect(self._on_conc_changed)
        header.addWidget(self.conc_combo)
        header.addSpacing(8)

        self.retry_all_btn = QPushButton()
        self.retry_all_btn.setObjectName("PrimaryBtn")
        self.retry_all_btn.clicked.connect(self.retry_all_clicked.emit)
        self.retry_all_btn.setVisible(False)
        header.addWidget(self.retry_all_btn)

        self.clear_btn = QPushButton()
        self.clear_btn.setObjectName("SecondaryBtn")
        self.clear_btn.clicked.connect(self.clear_completed_clicked.emit)
        self.clear_btn.setVisible(False)
        header.addWidget(self.clear_btn)
        root.addLayout(header)

        self.speed_graph = SpeedGraphWidget()
        self.speed_graph.setVisible(False)
        root.addWidget(self.speed_graph)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 4, 6, 12)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

        self._building = False
        self.apply_strings(strings)

    def apply_strings(self, strings: AppStrings) -> None:
        self._building = True
        self._strings = strings
        self.page_title.setText(strings.tab_queue)
        self.conc_lbl.setText(strings.concurrent_downloads_label)
        for idx, n in enumerate(range(1, 6)):
            self.conc_combo.setItemText(idx, strings.concurrent_downloads_unit.format(n=n))
        self.retry_all_btn.setText(strings.retry_all_failed)
        self.clear_btn.setText(strings.clear_completed)
        self._building = False
        self._update_active_badge()
        self._render()

    def set_concurrency(self, value: int) -> None:
        clamped = max(1, min(5, int(value)))
        self._concurrency = clamped
        self._building = True
        self.conc_combo.setCurrentIndex(clamped - 1)
        self._building = False
        self._update_active_badge()

    def _on_conc_changed(self) -> None:
        if self._building:
            return
        val = int(self.conc_combo.currentData())
        self._concurrency = max(1, min(5, val))
        self._update_active_badge()
        self.concurrency_changed.emit(self._concurrency)

    def _update_active_badge(self) -> None:
        active = sum(
            1 for t in self._tasks
            if t.status in (DownloadStatus.DOWNLOADING, DownloadStatus.CONVERTING)
        )
        if active > 0:
            self.active_badge.setText(f"{active}/{self._concurrency}")
            self.active_badge.setVisible(True)
        else:
            self.active_badge.setVisible(False)

    def set_tasks(self, tasks: list[DownloadTask]) -> None:
        self._tasks = list(tasks)
        has_done = any(
            t.status in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED) for t in self._tasks
        )
        has_failed = any(t.status == DownloadStatus.FAILED for t in self._tasks)
        self.clear_btn.setVisible(has_done)
        self.retry_all_btn.setVisible(has_failed)
        total_bps = 0.0
        any_downloading = False
        for t in self._tasks:
            if t.status == DownloadStatus.DOWNLOADING:
                any_downloading = True
                bps = parse_speed_limit_bytes(t.speed)
                if bps:
                    total_bps += bps
        if any_downloading:
            self.speed_graph.push_sample(total_bps, label=self._strings.speed_graph_label)
            self.speed_graph.setVisible(True)
        elif not self.speed_graph.has_active_data():
            self.speed_graph.setVisible(False)
        self._update_active_badge()
        self._render()

    def _render(self) -> None:
        while self.list_layout.count():
            child = self.list_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        s = self._strings
        if not self._tasks:
            empty = QFrame()
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(24, 48, 24, 48)
            el.setSpacing(8)
            et = QLabel(s.queue_empty_title)
            et.setStyleSheet("font-size: 16px; font-weight: 700;")
            et.setAlignment(Qt.AlignmentFlag.AlignCenter)
            es = QLabel(s.queue_empty_subtitle)
            es.setObjectName("MutedText")
            es.setAlignment(Qt.AlignmentFlag.AlignCenter)
            es.setWordWrap(True)
            el.addWidget(et)
            el.addWidget(es)
            self.list_layout.addWidget(empty)
            self.list_layout.addStretch(1)
            return

        for task in self._tasks:
            self.list_layout.addWidget(self._build_task_card(task))
        self.list_layout.addStretch(1)

    def _build_task_card(self, task: DownloadTask) -> QFrame:
        s = self._strings
        card = QFrame()
        card.setObjectName("Card")
        outer = QVBoxLayout(card)
        outer.setContentsMargins(12, 10, 14, 10)
        outer.setSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(12)
        art = ArtworkLabel(self._cache, size=50, radius=10)
        art.set_url(task.track.thumbnail_url)
        row.addWidget(art)

        meta = QVBoxLayout()
        meta.setSpacing(2)
        t_lbl = QLabel(task.track.title)
        t_lbl.setStyleSheet("font-weight: 700;")
        t_lbl.setWordWrap(True)
        meta.addWidget(t_lbl)
        a_lbl = QLabel(task.track.artist)
        a_lbl.setObjectName("MutedText")
        meta.addWidget(a_lbl)

        badge_row = QHBoxLayout()
        if task.media_mode.value == "video":
            badge_text = f"VIDEO • {task.video_format.label} {task.video_quality.short_label}"
        elif task.media_mode.value == "file":
            badge_text = f"FILE • {task.direct_connections}x"
        else:
            badge_text = (
                f"{task.format.label} {task.quality.short_label}"
                if task.format.supports_bitrate
                else task.format.label
            )
        badge = QLabel(badge_text)
        badge.setObjectName("BadgeMint" if task.status == DownloadStatus.COMPLETED else "Badge")
        badge_row.addWidget(badge)
        if task.file_size_bytes > 0:
            sz = QLabel(format_file_size(task.file_size_bytes))
            sz.setObjectName("MutedText")
            badge_row.addWidget(sz)
        badge_row.addStretch(1)
        meta.addLayout(badge_row)
        row.addLayout(meta, 1)

        if task.status in (DownloadStatus.QUEUED, DownloadStatus.DOWNLOADING, DownloadStatus.CONVERTING):
            p_btn = QPushButton(s.pause_btn)
            p_btn.setObjectName("SecondaryBtn")
            p_btn.clicked.connect(lambda _=False, tid=task.task_id: self.pause_clicked.emit(tid))
            c_btn = QPushButton(s.cancel)
            c_btn.setObjectName("SecondaryBtn")
            c_btn.clicked.connect(lambda _=False, tid=task.task_id: self.cancel_clicked.emit(tid))
            row.addWidget(p_btn)
            row.addWidget(c_btn)
        elif task.status == DownloadStatus.PAUSED:
            res_btn = QPushButton(s.resume_btn)
            res_btn.setObjectName("PrimaryBtn")
            res_btn.clicked.connect(lambda _=False, tid=task.task_id: self.resume_clicked.emit(tid))
            rf_btn = QPushButton(s.refresh_link_btn)
            rf_btn.setObjectName("SecondaryBtn")
            rf_btn.clicked.connect(lambda _=False, tid=task.task_id: self.refresh_link_clicked.emit(tid))
            rm_btn = QPushButton(s.remove)
            rm_btn.setObjectName("SecondaryBtn")
            rm_btn.clicked.connect(lambda _=False, tid=task.task_id: self.remove_clicked.emit(tid))
            row.addWidget(res_btn)
            row.addWidget(rf_btn)
            row.addWidget(rm_btn)
        elif task.status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED):
            r_btn = QPushButton(s.retry)
            r_btn.setObjectName("PrimaryBtn")
            r_btn.clicked.connect(lambda _=False, tid=task.task_id: self.retry_clicked.emit(tid))
            rf_btn = QPushButton(s.refresh_link_btn)
            rf_btn.setObjectName("SecondaryBtn")
            rf_btn.clicked.connect(lambda _=False, tid=task.task_id: self.refresh_link_clicked.emit(tid))
            rm_btn = QPushButton(s.remove)
            rm_btn.setObjectName("SecondaryBtn")
            rm_btn.clicked.connect(lambda _=False, tid=task.task_id: self.remove_clicked.emit(tid))
            row.addWidget(r_btn)
            row.addWidget(rf_btn)
            row.addWidget(rm_btn)
        elif task.status == DownloadStatus.COMPLETED:
            done_lbl = QLabel("✓")
            done_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #2DD4BF;")
            row.addWidget(done_lbl)
        outer.addLayout(row)

        if task.status in (DownloadStatus.DOWNLOADING, DownloadStatus.CONVERTING, DownloadStatus.PAUSED):
            pb = QProgressBar()
            pb.setRange(0, 100)
            pb.setValue(int(task.progress * 100))
            pb.setTextVisible(False)
            outer.addWidget(pb)

        status_text = {
            DownloadStatus.QUEUED: s.status_queued,
            DownloadStatus.DOWNLOADING: f"{s.status_downloading} {int(task.progress * 100)}%",
            DownloadStatus.CONVERTING: s.status_converting,
            DownloadStatus.PAUSED: f"{s.status_paused} {int(task.progress * 100)}%",
            DownloadStatus.COMPLETED: s.status_completed,
            DownloadStatus.FAILED: s.status_failed,
            DownloadStatus.CANCELLED: s.status_cancelled,
        }[task.status]

        footer = QHBoxLayout()
        st = QLabel(status_text)
        st.setObjectName("MutedText")
        footer.addWidget(st)
        footer.addStretch(1)
        detail = " • ".join(p for p in (task.speed, f"ETA {task.eta}" if task.eta else "") if p)
        if detail:
            dl = QLabel(detail)
            dl.setObjectName("MutedText")
            footer.addWidget(dl)
        outer.addLayout(footer)

        if task.error_message:
            err_row = QHBoxLayout()
            err = QLabel(task.error_message)
            err.setStyleSheet("color: #FF5E6C; font-size: 12px;")
            err.setWordWrap(True)
            err_row.addWidget(err, 1)
            copy_btn = QPushButton(s.copy_log)
            copy_btn.setObjectName("SecondaryBtn")
            copy_btn.clicked.connect(
                lambda _=False, msg=f"{task.track.title} ({task.track.url}): {task.error_message}": self.copy_log_clicked.emit(msg)
            )
            err_row.addWidget(copy_btn)
            outer.addLayout(err_row)

        return card
