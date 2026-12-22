from unittest.mock import Mock

from desktop.main_window import MainWindow
from desktop.workers.object_worker import ObjectWorker
from desktop.workers.vision_worker import VisionWorker


def test_vision_worker_stop_does_not_block_ui_thread(monkeypatch):
    worker = VisionWorker()
    wait = Mock()
    monkeypatch.setattr(worker, "wait", wait)
    worker.stop()
    wait.assert_not_called()


def test_object_worker_stop_does_not_block_ui_thread(monkeypatch):
    worker = ObjectWorker("dummy.mp4")
    wait = Mock()
    monkeypatch.setattr(worker, "wait", wait)
    worker.stop()
    wait.assert_not_called()


def test_switching_page_does_not_stop_monitor(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    stop_monitor = Mock()
    window.monitor.on_hide = stop_monitor
    window._switch_page(2)
    stop_monitor.assert_not_called()
    assert window.stack.currentIndex() == 2
