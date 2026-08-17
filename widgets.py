import datetime

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QGraphicsObject,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from graph import LANE_W, MARGIN_X, MARGIN_Y, NODE_R, ROW_H, CommitNode

LANE_COLORS = [
    "#e06c75", "#61afef", "#98c379", "#d19a66", "#c678dd",
    "#56b6c2", "#e5c07b", "#f47067", "#51afef", "#a8cc8c",
    "#f69e9e", "#8ecae6", "#f4a261", "#cdb4db", "#70d6ff",
]

CHIP_COLORS = {
    "head": "#e06c75",
    "branch": "#98c379",
    "remote": "#61afef",
    "tag": "#e5c07b",
}

SUBJECT_COLOR = "#c9d1d9"
SUBJECT_MAX = 48


def lane_color(i: int) -> QColor:
    return QColor(LANE_COLORS[i % len(LANE_COLORS)])


class CommitNodeItem(QGraphicsObject):
    selected_changed = Signal()

    def __init__(self, node: CommitNode):
        super().__init__()
        self.node = node
        self.selected = False
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsObject.GraphicsItemFlag.ItemIsSelectable, False)
        self._font = QFont("Microsoft YaHei", 8)
        self._fm = QFontMetrics(self._font)
        self._chip_widths = [
            self._fm.horizontalAdvance(name) + 12 for _, name in node.refs
        ]
        subj = node.subject if len(node.subject) <= SUBJECT_MAX else node.subject[: SUBJECT_MAX - 3] + "..."
        self._subj_w = self._fm.horizontalAdvance(subj)

    def boundingRect(self) -> QRectF:
        c = self.node
        cx = MARGIN_X + c.lane * LANE_W
        cy = MARGIN_Y + c.row * ROW_H
        chip_total = sum(self._chip_widths) + max(0, len(c.refs) - 1) * 4
        right = cx + NODE_R + 8 + chip_total + 4 + self._subj_w + 8
        return QRectF(cx - NODE_R - 4, cy - NODE_R - 14,
                      right - (cx - NODE_R - 4), NODE_R * 2 + 22)

    def paint(self, painter: QPainter, option, widget=None):
        c = self.node
        cx = MARGIN_X + c.lane * LANE_W
        cy = MARGIN_Y + c.row * ROW_H
        color = lane_color(c.lane)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        head = any(kind == "head" for kind, _ in c.refs)
        painter.setBrush(color)
        if self.selected:
            painter.setPen(QPen(QColor("#ffffff"), 2.6))
        elif head:
            painter.setPen(QPen(QColor("#ffffff"), 1.6))
        else:
            painter.setPen(QPen(color.darker(150), 1.2))
        painter.drawEllipse(QPointF(cx, cy), NODE_R, NODE_R)
        if head:
            tri = QPolygonF([
                QPointF(cx - NODE_R, cy - NODE_R - 4),
                QPointF(cx - NODE_R + 8, cy - NODE_R - 4),
                QPointF(cx - NODE_R + 4, cy - NODE_R - 11),
            ])
            painter.setBrush(QColor("#e06c75"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(tri)

        font = QFont("Microsoft YaHei", 8)
        painter.setFont(font)
        x = cx + NODE_R + 8
        y = cy - 8
        for (kind, name), w in zip(c.refs, self._chip_widths):
            color = QColor(CHIP_COLORS.get(kind, "#7f848e"))
            painter.setBrush(color)
            painter.setPen(QPen(color.darker(140), 1))
            painter.drawRoundedRect(QRectF(x, y, w, 16), 4, 4)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QPointF(x + 6, y + 12), name)
            x += w + 4

        subj = c.subject if len(c.subject) <= SUBJECT_MAX else c.subject[: SUBJECT_MAX - 3] + "..."
        painter.setPen(QColor(SUBJECT_COLOR))
        painter.drawText(QPointF(x + 4, cy + 4), subj)

    def mousePressEvent(self, event):
        self.selected = True
        self.update()
        self.selected_changed.emit()
        super().mousePressEvent(event)

    def hoverEnterEvent(self, event):
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self.unsetCursor()
        super().hoverLeaveEvent(event)


class GraphScene(QGraphicsScene):
    commit_selected = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.nodes_by_hash = {}

    def rebuild(self, commits: list, lane_count: int):
        self.clear()
        self.nodes_by_hash = {}
        fm = QFontMetrics(QFont("Microsoft YaHei", 8))
        max_row_w = 0
        for c in commits:
            chip_total = sum(fm.horizontalAdvance(name) + 12 for _, name in c.refs)
            chip_total += max(0, len(c.refs) - 1) * 4
            subj = c.subject if len(c.subject) <= SUBJECT_MAX else c.subject[: SUBJECT_MAX - 3] + "..."
            row_w = NODE_R + 8 + chip_total + 4 + fm.horizontalAdvance(subj) + 8
            max_row_w = max(max_row_w, row_w)
        width = MARGIN_X + lane_count * LANE_W + max_row_w
        height = MARGIN_Y + len(commits) * ROW_H + 60
        self.setSceneRect(0, 0, max(width, 400), max(height, 300))

        for c in commits:
            item = CommitNodeItem(c)
            item.setPos(0, 0)
            item.setZValue(1)
            item.selected_changed.connect(lambda ci=item: self._on_selected(ci))
            self.addItem(item)
            self.nodes_by_hash[c.hash] = item

        for c in commits:
            cx = MARGIN_X + c.lane * LANE_W
            cy = MARGIN_Y + c.row * ROW_H
            color = lane_color(c.lane)
            for p in c.parents:
                parent_item = self.nodes_by_hash.get(p)
                if parent_item is None:
                    continue
                px = MARGIN_X + parent_item.node.lane * LANE_W
                py = MARGIN_Y + parent_item.node.row * ROW_H
                path = QPainterPath()
                path.moveTo(cx, cy)
                if parent_item.node.lane == c.lane:
                    path.lineTo(px, py)
                else:
                    path.lineTo(cx, py)
                    path.lineTo(px, py)
                item = QGraphicsPathItem(path)
                pen = QPen(color, 1.8)
                if parent_item.node.lane != c.lane:
                    pen.setColor(QColor(color).darker(120))
                    pen.setWidth(1.4)
                item.setPen(pen)
                item.setZValue(0)
                self.addItem(item)

    def _on_selected(self, item: CommitNodeItem):
        for it in self.items():
            if isinstance(it, CommitNodeItem) and it is not item:
                it.selected = False
                it.update()
        self.commit_selected.emit(item.node)

    def show_message(self, text: str):
        self.clear()
        self.nodes_by_hash = {}
        self.setSceneRect(0, 0, 900, 400)
        item = QGraphicsTextItem(text)
        item.setDefaultTextColor(QColor("#8b949e"))
        f = item.font()
        f.setPointSize(16)
        item.setFont(f)
        item.setPos(20, 20)
        item.setZValue(2)
        self.addItem(item)


class GraphView(QGraphicsView):
    commit_clicked = Signal(object)
    commit_double_clicked = Signal(object)
    context_action = Signal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = GraphScene(self)
        self.setScene(self._scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setBackgroundBrush(QColor("#1e2127"))
        self._scene.commit_selected.connect(self.commit_clicked.emit)
        self._panning = False
        self._pan_last = None

    def wheelEvent(self, event):
        factor = 1.2 if event.angleDelta().y() > 0 else 1 / 1.2
        scale = self.transform().m11() * factor
        if 0.05 <= scale <= 12:
            self.scale(factor, factor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            item = self.itemAt(event.position().toPoint())
            if item is None:
                self._panning = True
                self._pan_last = event.position()
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._panning and self._pan_last is not None:
            delta = event.position() - self._pan_last
            self._pan_last = event.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(delta.y()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._panning:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _node_at(self, view_pos) -> CommitNodeItem:
        item = self.itemAt(view_pos)
        if isinstance(item, CommitNodeItem):
            return item
        return None

    def mouseDoubleClickEvent(self, event):
        node = self._node_at(event.position().toPoint())
        if node:
            self.commit_double_clicked.emit(node.node)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event):
        from PySide6.QtWidgets import QMenu

        node = self._node_at(event.pos())
        menu = QMenu(self)
        if node:
            menu.addAction("在此提交新建分支", lambda: self.context_action.emit("new_branch", node.node))
            menu.addAction("签出到此提交（分离HEAD）", lambda: self.context_action.emit("detach", node.node))
            menu.addAction("复制提交哈希", lambda: self.context_action.emit("copy_hash", node.node))
        menu.addAction("刷新", lambda: self.context_action.emit("refresh", None))
        menu.exec(event.globalPos())


class BranchPanel(QWidget):
    checkout_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(QLabel("本地分支"))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(
            lambda item: self.checkout_requested.emit(item.text())
        )
        layout.addWidget(self.list, 3)

        layout.addWidget(QLabel("远程分支"))
        self.remote_list = QListWidget()
        layout.addWidget(self.remote_list, 2)

    def set_branches(self, branches: list, current: str):
        self.list.clear()
        for name, _ in branches:
            item = QListWidgetItem(name)
            if name == current:
                item.setText(f"● {name}  (当前)")
            self.list.addItem(item)

    def set_remote_branches(self, branches: list):
        self.remote_list.clear()
        for name in branches:
            self.remote_list.addItem(name)


class CommitInfoPanel(QTextBrowser):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setOpenExternalLinks(True)
        self.show_placeholder()

    def show_placeholder(self):
        self.setHtml("<p style='color:#8b949e'>点击图上的提交节点查看详情</p>")

    def show_commit(self, node: CommitNode, body: str):
        refs = "，".join(name for _, name in node.refs) if node.refs else "—"
        date = datetime.datetime.fromtimestamp(node.time).strftime("%Y-%m-%d %H:%M:%S") if node.time else "—"
        parents = " ".join(p[:8] for p in node.parents) if node.parents else "—"
        html = (
            f"<h3>{node.subject}</h3>"
            f"<table style='color:#c9d1d9'>"
            f"<tr><td>哈希</td><td><code>{node.hash}</code></td></tr>"
            f"<tr><td>作者</td><td>{node.author}</td></tr>"
            f"<tr><td>时间</td><td>{date}</td></tr>"
            f"<tr><td>引用</td><td>{refs}</td></tr>"
            f"<tr><td>父提交</td><td>{parents}</td></tr>"
            f"</table>"
            f"<hr/><pre>{body}</pre>"
        )
        self.setHtml(html)
