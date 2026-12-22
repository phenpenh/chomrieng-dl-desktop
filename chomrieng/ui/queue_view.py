from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import DownloadStatus, DownloadTask, format_file_size
from ..strings import AppStrings
from .widgets import ArtworkLabel, ImageCache


class QueueView(QWidget):
    cancel_clicked = Signal(str)
    retry_clicked = Signal(str)
    remove_clicked = Signal(str)
    clear_completed_clicked = Signal()

    def __init__(self, image_cache: ImageCache, strings: AppStrings) -> None:
        super().__init__()
        self._cache = image_cache
        self._strings = strings
        self._tasks: list[DownloadTask] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        header.addWidget(self.page_title)
        header.addStretch(1)
        self.clear_btn = QPushButton()
        self.clear_btn.setObjectName("SecondaryBtn")
        self.clear_btn.clicked.connect(self.clear_completed_clicked.emit)
        self.clear_btn.setVisible(False)
        header.addWidget(self.clear_btn)
        root.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setContentsMargins(0, 4, 6, 12)
        self.list_layout.setSpacing(10)
        self.scroll.setWidget(self.list_container)
        root.addWidget(self.scroll, 1)

        self.apply_strings(strings)

    def apply_strings(self, strings: AppStrings) -> None:
        self._strings = strings
        self.page_title.setText(strings.tab_queue)
        self.clear_btn.setText(strings.clear_completed)
        self._render()

    def set_tasks(self, tasks: list[DownloadTask]) -> None:
        self._tasks = list(tasks)
        has_done = any(
            t.status in (DownloadStatus.COMPLETED, DownloadStatus.CANCELLED) for t in self._tasks
        )
        self.clear_btn.setVisible(has_done)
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
            c_btn = QPushButton(s.cancel)
            c_btn.setObjectName("SecondaryBtn")
            c_btn.clicked.connect(lambda _=False, tid=task.task_id: self.cancel_clicked.emit(tid))
            row.addWidget(c_btn)
        elif task.status in (DownloadStatus.FAILED, DownloadStatus.CANCELLED):
            r_btn = QPushButton(s.retry)
            r_btn.setObjectName("PrimaryBtn")
            r_btn.clicked.connect(lambda _=False, tid=task.task_id: self.retry_clicked.emit(tid))
            rm_btn = QPushButton(s.remove)
            rm_btn.setObjectName("SecondaryBtn")
            rm_btn.clicked.connect(lambda _=False, tid=task.task_id: self.remove_clicked.emit(tid))
            row.addWidget(r_btn)
            row.addWidget(rm_btn)
        elif task.status == DownloadStatus.COMPLETED:
            done_lbl = QLabel("✓")
            done_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #2DD47E;")
            row.addWidget(done_lbl)
        outer.addLayout(row)

        if task.status in (DownloadStatus.DOWNLOADING, DownloadStatus.CONVERTING):
            pb = QProgressBar()
            pb.setRange(0, 100)
            pb.setValue(int(task.progress * 100))
            pb.setTextVisible(False)
            outer.addWidget(pb)

        status_text = {
            DownloadStatus.QUEUED: s.status_queued,
            DownloadStatus.DOWNLOADING: f"{s.status_downloading} {int(task.progress * 100)}%",
            DownloadStatus.CONVERTING: s.status_converting,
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
            err = QLabel(task.error_message)
            err.setStyleSheet("color: #FF5E6C; font-size: 12px;")
            err.setWordWrap(True)
            outer.addWidget(err)

        return card
