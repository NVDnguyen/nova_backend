# utils/checkout_worker.py
from PyQt5.QtCore import QRunnable, QThreadPool, pyqtSignal, QObject

class CheckoutWorkerSignals(QObject):
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)

class CheckoutWorker(QRunnable):
    def __init__(self, api_client, payload):
        super().__init__()
        self.api_client = api_client
        self.payload = payload
        self.signals = CheckoutWorkerSignals()

    def run(self):
        try:
            response = self.api_client.post("/api/orders/checkout", json_data=self.payload)
            self.signals.finished.emit(response.json())
        except Exception as e:
            self.signals.error.emit(str(e))
