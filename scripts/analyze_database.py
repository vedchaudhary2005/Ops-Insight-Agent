
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "data" / "chinook.db"

connection = sqlite3.connect(DB_FILE)
cursor = connection.cursor()

# 1. Total revenue and average invoice value
cursor.execute("""
    SELECT
        SUM(Total),
        AVG(Total),
        COUNT(*)
    FROM Invoice
""")

revenue, average_invoice, invoice_count = cursor.fetchone()

print("OBSERVATION 1")
print("Total revenue:", round(revenue, 2))
print("Average invoice:", round(average_invoice, 2))
print("Total invoices:", invoice_count)

# 2. Invoice date range
cursor.execute("""
    SELECT MIN(InvoiceDate), MAX(InvoiceDate)
    FROM Invoice
""")

start_date, end_date = cursor.fetchone()

print("\nOBSERVATION 2")
print("First invoice:", start_date)
print("Last invoice:", end_date)

# 3. Average purchased items per invoice
cursor.execute("""
    SELECT
        COUNT(*),
        COUNT(DISTINCT InvoiceId),
        AVG(Quantity)
    FROM InvoiceLine
""")

line_count, invoice_count_with_items, avg_quantity = cursor.fetchone()

print("\nOBSERVATION 3")
print("Total invoice lines:", line_count)
print("Invoices with items:", invoice_count_with_items)
print("Average quantity per invoice line:", round(avg_quantity, 2))

connection.close()
