# test_auth.py
import os
from dotenv import load_dotenv
from azure.identity import InteractiveBrowserCredential
from azure.kusto.data import KustoClient, KustoConnectionStringBuilder

# Load .env
load_dotenv()
CLUSTER = os.getenv("KUSTO_CLUSTER_URL")
DB = os.getenv("KUSTO_DATABASE_NAME")
TENANT = os.getenv("AZURE_TENANT_ID", "common")

print("1. Starting Authentication... (Please watch your browser)")
try:
    # This should pop up the browser
    cred = InteractiveBrowserCredential(tenant_id=TENANT)
    
    print("2. Building Connection String...")
    kcsb = KustoConnectionStringBuilder.with_azure_token_credential(CLUSTER, cred)
    
    print("3. Creating Client...")
    client = KustoClient(kcsb)
    
    print(f"4. Executing Query against {DB}...")
    response = client.execute(DB, "print Status='Success'")
    
    print("5. RESULT:", response.primary_results[0][0]['Status'])

except Exception as e:
    print("\nERROR:", e)