import sys
import os
import pandas as pd
from dotenv import load_dotenv

from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QPlainTextEdit, QPushButton, QTableView, 
                             QLabel, QMessageBox)
from PyQt6.QtCore import QAbstractTableModel, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QFont

# Azure Imports
from azure.kusto.data import KustoClient, KustoConnectionStringBuilder
from azure.identity import DeviceCodeCredential # <--- THE FIX

# --- CONFIG ---
load_dotenv()
CLUSTER_URL = os.getenv("KUSTO_CLUSTER_URL")
DATABASE_NAME = os.getenv("KUSTO_DATABASE_NAME")

# Force "common" to avoid Business Tenant MFA errors
TENANT_ID = "common" 

# --- DATA MODEL ---
class PandasModel(QAbstractTableModel):
    def __init__(self, data=pd.DataFrame()):
        super().__init__()
        self._data = data
    def rowCount(self, p=None): return self._data.shape[0]
    def columnCount(self, p=None): return self._data.shape[1]
    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if index.isValid() and role == Qt.ItemDataRole.DisplayRole:
            return str(self._data.iloc[index.row(), index.column()])
        return None

# --- WORKER THREAD ---
class QueryThread(QThread):
    result_ready = pyqtSignal(object)
    error_occurred = pyqtSignal(str)
    auth_message = pyqtSignal(str) # New signal to tell user to check terminal

    def __init__(self, query):
        super().__init__()
        self.query = query
        self.client = None

    def run(self):
        try:
            # Connect on first run
            if not self.client:
                self.auth_message.emit("⚠ ACTION REQUIRED: Check your Terminal/Console for the Login Code!")
                
                # DeviceCodeCredential works exactly like 'az login --use-device-code'
                # It prints the code to the VS Code/Command Prompt terminal
                print("\n" + "="*60)
                print(" WAITING FOR LOGIN...")
                print(" COPY THE CODE BELOW AND ENTER IT AT https://microsoft.com/devicelogin")
                print("="*60 + "\n")
                
                cred = DeviceCodeCredential(tenant_id=TENANT_ID)
                
                kcsb = KustoConnectionStringBuilder.with_azure_token_credential(CLUSTER_URL, credential=cred)
                self.client = KustoClient(kcsb)
                print("DEBUG: Authentication Successful!")

            # Execute
            response = self.client.execute(DATABASE_NAME, self.query)
            data = [row.to_dict() for row in response.primary_results[0]]
            self.result_ready.emit(pd.DataFrame(data))

        except Exception as e:
            self.error_occurred.emit(str(e))

# --- MAIN WINDOW ---
class KustoCopilotApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kusto Copilot (Device Code Mode)")
        self.resize(1000, 700)
        self.init_ui()

    def init_ui(self):
        main = QWidget()
        layout = QVBoxLayout()
        
        self.input_query = QPlainTextEdit()
        self.input_query.setPlaceholderText("StormEvents | take 10")
        self.input_query.setFont(QFont("Consolas", 11))
        
        self.btn_run = QPushButton("Run Query")
        self.btn_run.clicked.connect(self.run_query)
        self.btn_run.setStyleSheet("background-color: #0078d4; color: white; padding: 10px; font-weight: bold;")

        self.status = QLabel("Ready")
        self.status.setWordWrap(True) # Allow long messages
        self.table = QTableView()

        layout.addWidget(QLabel("KQL Query:"))
        layout.addWidget(self.input_query)
        layout.addWidget(self.btn_run)
        layout.addWidget(self.status)
        layout.addWidget(self.table)
        main.setLayout(layout)
        self.setCentralWidget(main)
        
        self.worker = None # Worker placeholder

    def run_query(self):
        query_text = self.input_query.toPlainText().strip()
        if not query_text: return

        self.btn_run.setEnabled(False)
        self.status.setText("Starting...")
        
        # Create thread ONLY if not exists or reuse logic is handled (simplified here to always recreate for safety)
        # Note: In prod, keep the thread alive to reuse 'self.client' inside it. 
        # For this MVP, we re-instantiate, but the Credential caches the token, so it's fast after 1st time.
        if self.worker is None:
            self.worker = QueryThread(query_text)
            self.worker.result_ready.connect(self.handle_success)
            self.worker.error_occurred.connect(self.handle_error)
            self.worker.auth_message.connect(self.handle_auth_msg)
        else:
            self.worker.query = query_text # Update query for existing worker

        self.worker.start()

    def handle_auth_msg(self, msg):
        self.status.setText(msg)
        self.status.setStyleSheet("color: orange; font-weight: bold; font-size: 14px;")
        QMessageBox.information(self, "Login Required", "Please check your Terminal/Command Prompt.\n\nCopy the code and paste it at microsoft.com/devicelogin")

    def handle_success(self, df):
        self.table.setModel(PandasModel(df))
        self.status.setText(f"Success! {len(df)} rows.")
        self.status.setStyleSheet("color: green;")
        self.btn_run.setEnabled(True)

    def handle_error(self, msg):
        QMessageBox.critical(self, "Error", msg)
        self.status.setText("Error occurred")
        self.status.setStyleSheet("color: red;")
        self.btn_run.setEnabled(True)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = KustoCopilotApp()
    win.show()
    sys.exit(app.exec())