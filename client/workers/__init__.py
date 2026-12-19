"""Workers package - Export all workers."""
from client.workers.base_worker import BaseWorker, WorkerSignals, WorkerManager, worker_manager
from client.workers.connect_worker import ConnectWorker, RefreshWorker
from client.workers.upload_worker import UploadWorker, MultiUploadWorker
from client.workers.download_worker import DownloadWorker, MultiDownloadWorker
from client.workers.delete_worker import DeleteWorker, MultiDeleteWorker
from client.workers.demo_worker import (
    DemoConnectWorker, DemoRefreshWorker,
    DemoUploadWorker, DemoDownloadWorker, DemoDeleteWorker
)

__all__ = [
    # Base
    "BaseWorker", "WorkerSignals", "WorkerManager", "worker_manager",
    # Real workers
    "ConnectWorker", "RefreshWorker",
    "UploadWorker", "MultiUploadWorker",
    "DownloadWorker", "MultiDownloadWorker",
    "DeleteWorker", "MultiDeleteWorker",
    # Demo workers
    "DemoConnectWorker", "DemoRefreshWorker",
    "DemoUploadWorker", "DemoDownloadWorker", "DemoDeleteWorker",
]